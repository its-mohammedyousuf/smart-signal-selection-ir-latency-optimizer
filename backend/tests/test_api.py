from __future__ import annotations

import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import pandas as pd
from fastapi.testclient import TestClient

from app.main import allowed_frontend_origins, app
from app.sample_data import build_sample_panel


class ApiWorkflowTests(unittest.TestCase):
    def test_frontend_origins_include_local_and_configured_origins(self) -> None:
        with patch.dict(
            os.environ,
            {
                "FRONTEND_ORIGINS": (
                    "https://ir-optimizer.vercel.app, "
                    "https://preview-ir-optimizer.vercel.app"
                )
            },
        ):
            self.assertEqual(
                allowed_frontend_origins(),
                [
                    "http://localhost:3000",
                    "http://127.0.0.1:3000",
                    "https://ir-optimizer.vercel.app",
                    "https://preview-ir-optimizer.vercel.app",
                ],
            )

    def test_sample_and_saved_simulation_workflow(self) -> None:
        with TemporaryDirectory() as directory:
            database = Path(directory) / "experiments.sqlite3"
            with patch.dict(os.environ, {"IR_OPTIMIZER_DB_PATH": str(database)}):
                with TestClient(app) as client:
                    self.assertEqual(client.get("/api/v1/health").status_code, 200)

                    overview = client.get("/api/v1/overview")
                    self.assertEqual(overview.status_code, 200)
                    self.assertEqual(len(overview.json()["signals"]), 3)
                    self.assertEqual(overview.json()["dataset"]["id"], "uci-dow-jones-2011")
                    self.assertEqual(overview.json()["periods_per_year"], 52)

                    sample = client.get("/api/v1/sample.csv")
                    self.assertEqual(sample.status_code, 200)
                    self.assertIn("text/csv", sample.headers["content-type"])
                    self.assertEqual(
                        sample.text.splitlines()[0],
                        "timestamp,asset,forward_return,benchmark_return,"
                        "ma_crossover,rsi_reversal,macd_momentum,sentiment",
                    )

                    for invalid_request in (
                        {"top_n": 5},
                        {"latency_bars": 21},
                        {"transaction_cost_bps": 101},
                        {"strategy": "live_trading"},
                    ):
                        self.assertEqual(
                            client.post(
                                "/api/v1/experiments",
                                json=invalid_request,
                            ).status_code,
                            422,
                        )

                    created = client.post(
                        "/api/v1/experiments",
                        json={
                            "strategy": "top_n",
                            "top_n": 2,
                            "latency_bars": 1,
                            "transaction_cost_bps": 5.0,
                        },
                    )
                    self.assertEqual(created.status_code, 201)
                    experiment = created.json()
                    self.assertIn("net_return", experiment["result"]["constrained"])
                    self.assertNotIn("gross_return", experiment["result"]["constrained"])
                    self.assertEqual(
                        experiment["configuration"]["dataset_name"],
                        "UCI Dow Jones Index · Weekly (2011)",
                    )

                    saved = client.get("/api/v1/experiments")
                    self.assertEqual(saved.status_code, 200)
                    self.assertEqual(saved.json()[0]["id"], experiment["id"])

                    deleted = client.delete(f"/api/v1/experiments/{experiment['id']}")
                    self.assertEqual(deleted.status_code, 204)
                    self.assertEqual(
                        client.delete(f"/api/v1/experiments/{experiment['id']}").status_code,
                        404,
                    )
                    self.assertEqual(client.get("/api/v1/experiments").json(), [])

    def test_signal_panel_upload_becomes_active_and_can_be_reselected(self) -> None:
        with TemporaryDirectory() as directory:
            database = Path(directory) / "experiments.sqlite3"
            with patch.dict(os.environ, {"IR_OPTIMIZER_DB_PATH": str(database)}):
                with TestClient(app) as client:
                    csv_content = build_sample_panel(periods=16).to_csv(index=False)
                    uploaded = client.post(
                        "/api/v1/datasets",
                        params={"name": "Custom signal panel", "format": "signal_panel"},
                        content=csv_content,
                        headers={"Content-Type": "text/csv"},
                    )

                    self.assertEqual(uploaded.status_code, 201, uploaded.text)
                    dataset = uploaded.json()
                    self.assertTrue(dataset["is_active"])
                    self.assertEqual(dataset["signals"][0]["signal_id"], "ma_crossover")
                    self.assertEqual(client.get("/api/v1/overview").json()["dataset"]["id"], dataset["id"])
                    self.assertEqual(len(client.get("/api/v1/overview").json()["signals"]), 4)
                    detail = client.get(f"/api/v1/datasets/{dataset['id']}")
                    self.assertEqual(detail.status_code, 200)
                    self.assertEqual(len(detail.json()["preview"]), 8)
                    download = client.get(f"/api/v1/datasets/{dataset['id']}/csv")
                    self.assertEqual(download.status_code, 200)
                    self.assertTrue(download.text.startswith("timestamp,asset,forward_return"))

                    self.assertEqual(
                        client.post(f"/api/v1/datasets/{dataset['id']}/activate").status_code,
                        200,
                    )
                    self.assertEqual(client.delete(f"/api/v1/datasets/{dataset['id']}").status_code, 204)
                    self.assertEqual(
                        client.get("/api/v1/overview").json()["dataset"]["id"],
                        "uci-dow-jones-2011",
                    )

    def test_ohlcv_upload_derives_forecasts_without_inventing_sentiment(self) -> None:
        with TemporaryDirectory() as directory:
            database = Path(directory) / "experiments.sqlite3"
            with patch.dict(os.environ, {"IR_OPTIMIZER_DB_PATH": str(database)}):
                with TestClient(app) as client:
                    rows = []
                    dates = pd.date_range("2025-01-03", periods=12, freq="W-FRI")
                    for asset_index, asset in enumerate(("AAA", "BBB", "CCC")):
                        for period_index, date in enumerate(dates):
                            close = 50 + asset_index * 10 + period_index * (asset_index + 1)
                            rows.append(
                                {
                                    "date": date.strftime("%Y-%m-%d"),
                                    "stock": asset,
                                    "open": close - 0.5,
                                    "high": close + 1,
                                    "low": close - 1,
                                    "close": close,
                                    "volume": 1000 + period_index,
                                }
                            )
                    csv_content = pd.DataFrame(rows).to_csv(index=False)
                    uploaded = client.post(
                        "/api/v1/datasets",
                        params={"name": "Weekly OHLCV", "format": "ohlcv"},
                        content=csv_content,
                        headers={"Content-Type": "text/csv"},
                    )

                    self.assertEqual(uploaded.status_code, 201, uploaded.text)
                    dataset = uploaded.json()
                    self.assertEqual(dataset["periods_per_year"], 52)
                    self.assertEqual(
                        {signal["signal_id"] for signal in dataset["signals"]},
                        {"momentum_1p", "trend_4p", "reversal_1p"},
                    )
                    active = client.get("/api/v1/overview").json()
                    self.assertEqual(len(active["signals"]), 3)
                    self.assertNotIn("sentiment", {signal["signal_id"] for signal in active["signals"]})
                    simulation = client.post(
                        "/api/v1/experiments",
                        json={"strategy": "top_n", "top_n": 2, "latency_bars": 1},
                    )
                    self.assertEqual(simulation.status_code, 201, simulation.text)
                    self.assertEqual(simulation.json()["configuration"]["dataset_id"], dataset["id"])

    def test_invalid_upload_is_rejected_without_changing_active_dataset(self) -> None:
        with TemporaryDirectory() as directory:
            database = Path(directory) / "experiments.sqlite3"
            with patch.dict(os.environ, {"IR_OPTIMIZER_DB_PATH": str(database)}):
                with TestClient(app) as client:
                    invalid = client.post(
                        "/api/v1/datasets",
                        params={"name": "Invalid panel", "format": "signal_panel"},
                        content="timestamp,asset,forecast\n2026-01-01,A,1\n",
                        headers={"Content-Type": "text/csv"},
                    )
                    self.assertEqual(invalid.status_code, 422)
                    self.assertEqual(
                        client.get("/api/v1/overview").json()["dataset"]["id"],
                        "uci-dow-jones-2011",
                    )

    def test_upload_retention_limit_returns_conflict(self) -> None:
        with TemporaryDirectory() as directory:
            database = Path(directory) / "experiments.sqlite3"
            with patch.dict(os.environ, {"IR_OPTIMIZER_DB_PATH": str(database)}):
                with TestClient(app) as client:
                    csv_content = build_sample_panel(periods=4).to_csv(index=False)
                    for index in range(10):
                        response = client.post(
                            "/api/v1/datasets",
                            params={"name": f"Panel {index}", "format": "signal_panel"},
                            content=csv_content,
                            headers={"Content-Type": "text/csv"},
                        )
                        self.assertEqual(response.status_code, 201, response.text)

                    limited = client.post(
                        "/api/v1/datasets",
                        params={"name": "Too many", "format": "signal_panel"},
                        content=csv_content,
                        headers={"Content-Type": "text/csv"},
                    )
                    self.assertEqual(limited.status_code, 409)
                    self.assertIn("at most 10", limited.json()["detail"])


if __name__ == "__main__":
    unittest.main()
