from __future__ import annotations

import unittest

import pandas as pd

from app.data_processing import normalize_ohlcv, normalize_signal_panel


class DatasetNormalizationTests(unittest.TestCase):
    def test_ohlcv_uses_only_past_close_data_to_build_forecasts(self) -> None:
        rows = []
        dates = pd.date_range("2025-01-03", periods=5, freq="W-FRI")
        for asset_index, asset in enumerate(("AAA", "BBB")):
            for period_index, date in enumerate(dates):
                close = 100 + asset_index * 10 + period_index * 10
                rows.append(
                    {
                        "Date": date,
                        "Stock": asset,
                        "Open": close - 1,
                        "High": close + 2,
                        "Low": close - 2,
                        "Close": close,
                        "Volume": 1000,
                    }
                )

        panel = normalize_ohlcv(pd.DataFrame(rows))
        first_signal_date = dates[1].strftime("%Y-%m-%d")
        first_asset_row = panel[
            (panel["timestamp"] == first_signal_date) & (panel["asset"] == "AAA")
        ].iloc[0]

        self.assertAlmostEqual(first_asset_row["momentum_1p"], 10 / 100)
        self.assertAlmostEqual(first_asset_row["forward_return"], 10 / 110)
        self.assertEqual(panel.attrs["periods_per_year"], 52)
        self.assertEqual(
            set(panel.columns),
            {
                "timestamp",
                "asset",
                "forward_return",
                "benchmark_return",
                "momentum_1p",
                "trend_4p",
                "reversal_1p",
            },
        )

    def test_signal_panel_accepts_custom_forecast_names_and_decimal_returns(self) -> None:
        frame = pd.DataFrame(
            [
                {
                    "date": date,
                    "ticker": asset,
                    "forward_return": returned,
                    "benchmark_return": 0.0,
                    "My Forecast": forecast,
                }
                for date, returned, forecasts in (
                    ("2025-01-03", 0.01, (0.2, -0.2)),
                    ("2025-01-10", -0.01, (-0.1, 0.1)),
                )
                for asset, forecast in zip(("AAA", "BBB"), forecasts)
            ]
        )

        panel = normalize_signal_panel(frame)

        self.assertEqual(panel["asset"].unique().tolist(), ["AAA", "BBB"])
        self.assertIn("my_forecast", panel.columns)
        self.assertEqual(panel.attrs["periods_per_year"], 52)

    def test_ohlcv_rejects_duplicate_ticker_dates(self) -> None:
        frame = pd.DataFrame(
            [
                ["2025-01-03", "AAA", 10, 12, 9, 11, 100],
                ["2025-01-03", "AAA", 11, 12, 10, 11, 110],
            ],
            columns=["date", "symbol", "open", "high", "low", "close", "volume"],
        )

        with self.assertRaisesRegex(ValueError, "duplicate date and asset"):
            normalize_ohlcv(frame)

    def test_signal_panel_rejects_inconsistent_benchmark_for_same_date(self) -> None:
        frame = pd.DataFrame(
            [
                ["2025-01-03", "AAA", 0.01, 0.0, 0.1],
                ["2025-01-03", "BBB", -0.01, 0.02, -0.1],
            ],
            columns=[
                "timestamp",
                "asset",
                "forward_return",
                "benchmark_return",
                "forecast",
            ],
        )

        with self.assertRaisesRegex(ValueError, "Benchmark return must be the same"):
            normalize_signal_panel(frame)


if __name__ == "__main__":
    unittest.main()
