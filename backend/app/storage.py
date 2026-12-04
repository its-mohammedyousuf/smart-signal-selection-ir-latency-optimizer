from __future__ import annotations

import json
import os
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd

MAX_STORED_UPLOADS = 10


def database_path() -> Path:
    configured = os.environ.get("IR_OPTIMIZER_DB_PATH")
    if configured:
        return Path(configured)
    return Path(__file__).resolve().parents[1] / "data" / "experiments.sqlite3"


def _connect() -> sqlite3.Connection:
    path = database_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(path)
    connection.row_factory = sqlite3.Row
    return connection


def initialize_database() -> None:
    with closing(_connect()) as connection, connection:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS experiments (
                id TEXT PRIMARY KEY,
                created_at TEXT NOT NULL,
                configuration_json TEXT NOT NULL,
                result_json TEXT NOT NULL
            )
            """
        )
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS datasets (
                id TEXT PRIMARY KEY,
                created_at TEXT NOT NULL,
                metadata_json TEXT NOT NULL,
                panel_json TEXT NOT NULL,
                is_builtin INTEGER NOT NULL DEFAULT 0,
                is_active INTEGER NOT NULL DEFAULT 0
            )
            """
        )
        connection.execute(
            """
            CREATE UNIQUE INDEX IF NOT EXISTS one_active_dataset
            ON datasets (is_active)
            WHERE is_active = 1
            """
        )


def _dataset_json(panel: pd.DataFrame) -> str:
    return panel.to_json(orient="records", double_precision=15)


def _dataset_metadata_from_row(row: sqlite3.Row) -> dict[str, Any]:
    metadata = json.loads(row["metadata_json"])
    metadata.pop("default_active", None)
    metadata["created_at"] = row["created_at"]
    metadata["is_builtin"] = bool(row["is_builtin"])
    metadata["is_active"] = bool(row["is_active"])
    return metadata


def _dataset_from_row(row: sqlite3.Row) -> tuple[pd.DataFrame, dict[str, Any]]:
    metadata = _dataset_metadata_from_row(row)
    return pd.DataFrame(json.loads(row["panel_json"])), metadata


def register_builtin_datasets(
    datasets: list[tuple[pd.DataFrame, dict[str, Any]]],
) -> None:
    created_at = datetime.now(timezone.utc).isoformat()
    with closing(_connect()) as connection, connection:
        for panel, metadata in datasets:
            connection.execute(
                """
                INSERT INTO datasets
                    (id, created_at, metadata_json, panel_json, is_builtin, is_active)
                VALUES (?, ?, ?, ?, 1, 0)
                ON CONFLICT(id) DO UPDATE SET
                    metadata_json = excluded.metadata_json,
                    panel_json = excluded.panel_json
                WHERE datasets.is_builtin = 1
                """,
                (
                    metadata["id"],
                    created_at,
                    json.dumps(metadata, allow_nan=False),
                    _dataset_json(panel),
                ),
            )

        active = connection.execute(
            "SELECT id FROM datasets WHERE is_active = 1"
        ).fetchone()
        if active is None:
            default = next(
                (metadata for _, metadata in datasets if metadata.get("default_active")),
                None,
            )
            if default is not None:
                connection.execute(
                    "UPDATE datasets SET is_active = 1 WHERE id = ?",
                    (default["id"],),
                )


def list_datasets() -> list[dict[str, Any]]:
    with closing(_connect()) as connection, connection:
        rows = connection.execute(
            """
            SELECT id, created_at, metadata_json, is_builtin, is_active
            FROM datasets
            ORDER BY is_builtin DESC, created_at DESC, id
            """
        ).fetchall()
    return [_dataset_metadata_from_row(row) for row in rows]


def get_active_dataset() -> tuple[pd.DataFrame, dict[str, Any]]:
    with closing(_connect()) as connection, connection:
        row = connection.execute(
            """
            SELECT id, created_at, metadata_json, panel_json, is_builtin, is_active
            FROM datasets
            WHERE is_active = 1
            """
        ).fetchone()
    if row is None:
        raise RuntimeError("No active dataset is available; initialize the built-in datasets first.")
    return _dataset_from_row(row)


def get_dataset(dataset_id: str) -> tuple[pd.DataFrame, dict[str, Any]] | None:
    with closing(_connect()) as connection, connection:
        row = connection.execute(
            """
            SELECT id, created_at, metadata_json, panel_json, is_builtin, is_active
            FROM datasets
            WHERE id = ?
            """,
            (dataset_id,),
        ).fetchone()
    return _dataset_from_row(row) if row is not None else None


def save_dataset(
    panel: pd.DataFrame,
    metadata: dict[str, Any],
) -> dict[str, Any]:
    created_at = datetime.now(timezone.utc).isoformat()
    with closing(_connect()) as connection, connection:
        connection.execute("BEGIN IMMEDIATE")
        upload_count = connection.execute(
            "SELECT COUNT(*) FROM datasets WHERE is_builtin = 0"
        ).fetchone()[0]
        if upload_count >= MAX_STORED_UPLOADS:
            raise ValueError(
                f"The demo can store at most {MAX_STORED_UPLOADS} uploaded datasets. "
                "Delete an upload before adding another."
            )
        connection.execute("UPDATE datasets SET is_active = 0 WHERE is_active = 1")
        connection.execute(
            """
            INSERT INTO datasets
                (id, created_at, metadata_json, panel_json, is_builtin, is_active)
            VALUES (?, ?, ?, ?, 0, 1)
            """,
            (
                metadata["id"],
                created_at,
                json.dumps(metadata, allow_nan=False),
                _dataset_json(panel),
            ),
        )
    saved = get_dataset(metadata["id"])
    if saved is None:
        raise RuntimeError("The uploaded dataset was not available after saving.")
    return saved[1]


def activate_dataset(dataset_id: str) -> bool:
    with closing(_connect()) as connection, connection:
        exists = connection.execute(
            "SELECT 1 FROM datasets WHERE id = ?",
            (dataset_id,),
        ).fetchone()
        if exists is None:
            return False
        connection.execute("UPDATE datasets SET is_active = 0 WHERE is_active = 1")
        connection.execute(
            "UPDATE datasets SET is_active = 1 WHERE id = ?",
            (dataset_id,),
        )
    return True


def delete_dataset(dataset_id: str) -> bool:
    with closing(_connect()) as connection, connection:
        row = connection.execute(
            "SELECT is_builtin, is_active FROM datasets WHERE id = ?",
            (dataset_id,),
        ).fetchone()
        if row is None:
            return False
        if row["is_builtin"]:
            raise ValueError("Built-in datasets cannot be deleted.")

        was_active = bool(row["is_active"])
        connection.execute("DELETE FROM datasets WHERE id = ?", (dataset_id,))
        if was_active:
            fallback = connection.execute(
                """
                SELECT id FROM datasets
                WHERE is_builtin = 1
                ORDER BY CASE WHEN id = 'uci-dow-jones-2011' THEN 0 ELSE 1 END
                LIMIT 1
                """
            ).fetchone()
            if fallback is not None:
                connection.execute(
                    "UPDATE datasets SET is_active = 1 WHERE id = ?",
                    (fallback["id"],),
                )
    return True


def save_experiment(
    experiment_id: str,
    configuration: dict[str, Any],
    result: dict[str, Any],
) -> dict[str, Any]:
    created_at = datetime.now(timezone.utc).isoformat()
    with closing(_connect()) as connection, connection:
        connection.execute(
            """
            INSERT INTO experiments (id, created_at, configuration_json, result_json)
            VALUES (?, ?, ?, ?)
            """,
            (
                experiment_id,
                created_at,
                json.dumps(configuration, allow_nan=False),
                json.dumps(result, allow_nan=False),
            ),
        )
    return {
        "id": experiment_id,
        "created_at": created_at,
        "configuration": configuration,
        "result": result,
    }


def list_experiments() -> list[dict[str, Any]]:
    with closing(_connect()) as connection, connection:
        rows = connection.execute(
            """
            SELECT id, created_at, configuration_json, result_json
            FROM experiments
            ORDER BY created_at DESC
            """
        ).fetchall()
    return [
        {
            "id": row["id"],
            "created_at": row["created_at"],
            "configuration": json.loads(row["configuration_json"]),
            "result": json.loads(row["result_json"]),
        }
        for row in rows
    ]


def delete_experiment(experiment_id: str) -> bool:
    with closing(_connect()) as connection, connection:
        cursor = connection.execute(
            "DELETE FROM experiments WHERE id = ?",
            (experiment_id,),
        )
        return cursor.rowcount > 0
