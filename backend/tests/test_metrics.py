from __future__ import annotations

import unittest

import numpy as np
import pandas as pd

from app.metrics import _performance_metrics, _ratio, evaluate_signals, run_simulation
from app.sample_data import SIGNALS, build_sample_panel


class SignalEvaluationTests(unittest.TestCase):
    def test_evaluation_returns_finite_metrics_for_each_signal(self) -> None:
        result = evaluate_signals(build_sample_panel(periods=40, seed=9))

        self.assertEqual(len(result["signals"]), 4)
        for signal in result["signals"]:
            self.assertEqual(signal["observations"], 40)
            self.assertTrue(-1.0 <= signal["mean_ic"] <= 1.0)
            self.assertTrue(0.0 <= signal["hit_ratio"] <= 1.0)

    def test_metrics_match_hand_calculated_two_period_panel(self) -> None:
        rows = []
        forecasts_by_period = ([1.0, 0.0, -1.0], [-1.0, 0.0, 1.0])
        returns = [0.01, 0.0, -0.01]
        for period, forecasts in enumerate(forecasts_by_period):
            for asset_index, (forecast, actual) in enumerate(zip(forecasts, returns)):
                rows.append(
                    {
                        "timestamp": f"2026-01-0{period + 1}",
                        "asset": f"ASSET-{asset_index}",
                        "forward_return": actual,
                        "benchmark_return": 0.0,
                        **{signal_id: forecast for signal_id in SIGNALS},
                    }
                )

        result = evaluate_signals(pd.DataFrame(rows))
        metric = result["signals"][0]

        self.assertAlmostEqual(metric["mean_ic"], 0.0)
        self.assertAlmostEqual(metric["rank_ic"], 0.0)
        self.assertAlmostEqual(metric["icir"], 0.0)
        self.assertAlmostEqual(metric["hit_ratio"], 0.5)
        self.assertAlmostEqual(metric["mean_turnover"], 0.75)
        self.assertAlmostEqual(metric["simulated_ir"], 0.0)
        self.assertEqual(metric["observations"], 2)

    def test_sample_is_reproducible(self) -> None:
        first = build_sample_panel(periods=12, seed=14)
        second = build_sample_panel(periods=12, seed=14)

        self.assertTrue(first.equals(second))

    def test_evaluation_uses_only_signal_columns_present_in_panel(self) -> None:
        panel = build_sample_panel(periods=30, seed=12).drop(
            columns=["ma_crossover", "rsi_reversal", "sentiment"]
        )

        result = evaluate_signals(panel)

        self.assertEqual([signal["signal_id"] for signal in result["signals"]], ["macd_momentum"])


class SimulationTests(unittest.TestCase):
    def test_performance_metrics_use_compounded_return_and_peak_drawdown(self) -> None:
        net_returns = np.array([0.1, -0.2, 0.1])
        active_returns = np.array([0.05, -0.25, 0.05])
        turnovers = np.array([0.5, 0.25, 0.75])

        metrics = _performance_metrics(net_returns, active_returns, turnovers)

        self.assertAlmostEqual(metrics["net_return"], 1.1 * 0.8 * 1.1 - 1.0)
        self.assertAlmostEqual(
            metrics["annualized_volatility"],
            float(np.std(net_returns, ddof=1) * np.sqrt(252)),
        )
        self.assertAlmostEqual(metrics["max_drawdown"], -0.2)
        self.assertAlmostEqual(metrics["mean_turnover"], 0.5)
        self.assertEqual(metrics["periods"], 3)

    def test_annualized_metrics_use_dataset_frequency(self) -> None:
        metrics = _performance_metrics(
            np.array([0.01, -0.01]),
            np.array([0.02, -0.02]),
            np.array([0.5, 0.5]),
            periods_per_year=52,
        )

        self.assertAlmostEqual(
            metrics["annualized_volatility"],
            float(np.std([0.01, -0.01], ddof=1) * np.sqrt(52)),
        )

    def test_information_ratios_are_undefined_for_numerically_constant_returns(self) -> None:
        self.assertIsNone(_ratio(0.0, 1e-16))

    def test_initial_position_pays_turnover_cost(self) -> None:
        panel = build_sample_panel(periods=60, seed=4)
        without_cost = run_simulation(
            strategy="top_n",
            top_n=2,
            latency_bars=0,
            transaction_cost_bps=0.0,
            panel=panel,
        )
        with_cost = run_simulation(
            strategy="top_n",
            top_n=2,
            latency_bars=0,
            transaction_cost_bps=10.0,
            panel=panel,
        )

        self.assertAlmostEqual(
            with_cost["timeline"][0]["portfolio_return"],
            without_cost["timeline"][0]["portfolio_return"] - 0.0005,
        )
        self.assertGreater(with_cost["constrained"]["mean_turnover"], 0.5)

    def test_simulation_uses_a_held_out_period_and_returns_assumptions(self) -> None:
        result = run_simulation(
            strategy="top_n",
            top_n=2,
            latency_bars=1,
            transaction_cost_bps=5.0,
            panel=build_sample_panel(periods=60, seed=4),
        )

        self.assertEqual(result["training_periods"], 42)
        self.assertEqual(result["test_periods"], 17)
        self.assertEqual(len(result["selected_signals"]), 2)
        self.assertEqual(len(result["timeline"]), 17)
        self.assertTrue(result["assumptions"])
        self.assertIn("net_return", result["constrained"])
        self.assertNotIn("gross_return", result["constrained"])

    def test_rejects_latency_that_consumes_the_test_window(self) -> None:
        with self.assertRaises(ValueError):
            run_simulation(
                strategy="top_n",
                top_n=1,
                latency_bars=20,
                transaction_cost_bps=0.0,
                panel=build_sample_panel(periods=20, seed=4),
            )


if __name__ == "__main__":
    unittest.main()
