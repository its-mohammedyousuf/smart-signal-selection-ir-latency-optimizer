from __future__ import annotations

import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.main import allowed_frontend_origins, app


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
                    self.assertEqual(len(overview.json()["signals"]), 4)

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


if __name__ == "__main__":
    unittest.main()
