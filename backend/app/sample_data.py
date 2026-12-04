from __future__ import annotations

import numpy as np
import pandas as pd


ASSETS = ("ALFA", "BRAVO", "CHARLIE", "DELTA", "ECHO", "FOXTROT", "GOLF", "HOTEL")
SIGNALS = {
    "ma_crossover": "MA Crossover",
    "rsi_reversal": "RSI Reversal",
    "macd_momentum": "MACD Momentum",
    "sentiment": "Sentiment",
}
SIGNAL_NAMES = {
    **SIGNALS,
    "momentum_1p": "1-Period Momentum",
    "trend_4p": "4-Period Trend",
    "reversal_1p": "1-Period Reversal",
}


def build_sample_panel(periods: int = 200, seed: int = 31) -> pd.DataFrame:
    """Create reproducible synthetic daily data for demonstrating the workflow."""
    rng = np.random.default_rng(seed)
    asset_count = len(ASSETS)
    market_return = rng.normal(0.0002, 0.007, periods)
    latent_alpha = rng.normal(0.0, 0.006, (periods, asset_count))
    asset_noise = rng.normal(0.0, 0.007, (periods, asset_count))
    betas = rng.uniform(0.75, 1.25, asset_count)

    forward_return = (
        market_return[:, None] * betas[None, :]
        + latent_alpha
        + asset_noise
    )
    predictions = {
        "ma_crossover": 0.55 * latent_alpha + rng.normal(0.0, 0.008, (periods, asset_count)),
        "rsi_reversal": 0.25 * latent_alpha + rng.normal(0.0, 0.011, (periods, asset_count)),
        "macd_momentum": 0.72 * latent_alpha + rng.normal(0.0, 0.009, (periods, asset_count)),
        "sentiment": 0.10 * latent_alpha + rng.normal(0.0, 0.014, (periods, asset_count)),
    }

    dates = pd.bdate_range(end=pd.Timestamp.today().normalize(), periods=periods)
    rows: list[dict[str, object]] = []
    for time_index, date in enumerate(dates):
        benchmark = float(np.mean(forward_return[time_index]))
        for asset_index, asset in enumerate(ASSETS):
            row: dict[str, object] = {
                "timestamp": date.date().isoformat(),
                "asset": asset,
                "forward_return": float(forward_return[time_index, asset_index]),
                "benchmark_return": benchmark,
            }
            row.update(
                {
                    signal_id: float(values[time_index, asset_index])
                    for signal_id, values in predictions.items()
                }
            )
            rows.append(row)

    return pd.DataFrame(rows)


def grouped_sample(
    panel: pd.DataFrame | None = None,
) -> tuple[list[str], list[np.ndarray], list[np.ndarray], list[np.ndarray], np.ndarray]:
    data = panel if panel is not None else build_sample_panel()
    signal_ids = list(SIGNALS)
    dates: list[str] = []
    forecasts: list[np.ndarray] = []
    returns: list[np.ndarray] = []
    benchmarks: list[np.ndarray] = []
    for timestamp, group in data.groupby("timestamp", sort=True):
        ordered = group.sort_values("asset")
        dates.append(str(timestamp))
        forecasts.append(ordered[signal_ids].to_numpy(dtype=float))
        returns.append(ordered["forward_return"].to_numpy(dtype=float))
        benchmarks.append(ordered["benchmark_return"].to_numpy(dtype=float))
    return dates, forecasts, returns, benchmarks, np.asarray(benchmarks, dtype=float)
