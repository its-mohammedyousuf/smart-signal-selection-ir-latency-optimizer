from __future__ import annotations

import json
import os
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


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
