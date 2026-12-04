from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from app.sample_data import SIGNAL_NAMES, build_sample_panel

DEFAULT_PERIODS_PER_YEAR = 252
MINIMUM_NUMERICAL_SCALE = 1e-12
PANEL_COLUMNS = {"timestamp", "asset", "forward_return", "benchmark_return"}


def _signal_columns(panel: pd.DataFrame) -> list[str]:
    return [column for column in panel.columns if column not in PANEL_COLUMNS]


def _signal_name(signal_id: str) -> str:
    return SIGNAL_NAMES.get(signal_id, signal_id.replace("_", " ").title())


def _correlation(left: np.ndarray, right: np.ndarray) -> float | None:
    if left.size < 2 or right.size < 2:
        return None
    if np.std(left) == 0 or np.std(right) == 0:
        return None
    value = float(np.corrcoef(left, right)[0, 1])
    return value if np.isfinite(value) else None


def _weights_from_forecast(forecast: np.ndarray) -> np.ndarray:
    centered = forecast - np.mean(forecast)
    gross_exposure = float(np.sum(np.abs(centered)))
    if gross_exposure == 0:
        return np.zeros_like(centered)
    return centered / gross_exposure


def _ratio(
    mean_return: float,
    standard_deviation: float,
    periods_per_year: int = DEFAULT_PERIODS_PER_YEAR,
) -> float | None:
    if (
        standard_deviation <= MINIMUM_NUMERICAL_SCALE
        or not np.isfinite(standard_deviation)
    ):
        return None
    return float(mean_return / standard_deviation * np.sqrt(periods_per_year))


def evaluate_signals(
    panel: pd.DataFrame | None = None,
    periods_per_year: int = DEFAULT_PERIODS_PER_YEAR,
    sample_notice: str | None = None,
) -> dict[str, Any]:
    data = panel if panel is not None else build_sample_panel()
    signal_ids = _signal_columns(data)
    if not signal_ids:
        raise ValueError("The selected dataset does not contain any forecast columns.")
    return_streams: dict[str, list[float]] = {signal_id: [] for signal_id in signal_ids}
    previous_weights: dict[str, np.ndarray | None] = {signal_id: None for signal_id in signal_ids}
    benchmark_stream: list[float] = []
    ic_streams: dict[str, list[float]] = {signal_id: [] for signal_id in signal_ids}
    rank_ic_streams: dict[str, list[float]] = {signal_id: [] for signal_id in signal_ids}
    turnovers: dict[str, list[float]] = {signal_id: [] for signal_id in signal_ids}
    hits: dict[str, list[float]] = {signal_id: [] for signal_id in signal_ids}

    for _, group in data.groupby("timestamp", sort=True):
        ordered = group.sort_values("asset")
        actual = ordered["forward_return"].to_numpy(dtype=float)
        benchmark_stream.append(float(ordered["benchmark_return"].iloc[0]))

        for signal_id in signal_ids:
            forecast = ordered[signal_id].to_numpy(dtype=float)
            ic = _correlation(forecast, actual)
            rank_ic = _correlation(
                pd.Series(forecast).rank(method="average").to_numpy(),
                pd.Series(actual).rank(method="average").to_numpy(),
            )
            if ic is not None:
                ic_streams[signal_id].append(ic)
            if rank_ic is not None:
                rank_ic_streams[signal_id].append(rank_ic)

            weights = _weights_from_forecast(forecast)
            previous = previous_weights[signal_id]
            turnover = float(
                0.5 * np.sum(np.abs(weights))
                if previous is None
                else 0.5 * np.sum(np.abs(weights - previous))
            )
            previous_weights[signal_id] = weights
            turnovers[signal_id].append(turnover)
            return_streams[signal_id].append(float(np.dot(weights, actual)))
            active = (forecast != 0) & (actual != 0)
            if np.any(active):
                hits[signal_id].extend(
                    (np.sign(forecast[active]) == np.sign(actual[active])).astype(float).tolist()
                )

    benchmark = np.asarray(benchmark_stream, dtype=float)
    summaries: list[dict[str, Any]] = []
    for signal_id in signal_ids:
        signal_name = _signal_name(signal_id)
        ics = np.asarray(ic_streams[signal_id], dtype=float)
        rank_ics = np.asarray(rank_ic_streams[signal_id], dtype=float)
        portfolio = np.asarray(return_streams[signal_id], dtype=float)
        active_returns = portfolio - benchmark
        ic_std = float(np.std(ics, ddof=1)) if ics.size > 1 else 0.0
        summaries.append(
            {
                "signal_id": signal_id,
                "name": signal_name,
                "mean_ic": float(np.mean(ics)) if ics.size else 0.0,
                "rank_ic": float(np.mean(rank_ics)) if rank_ics.size else 0.0,
                "icir": (
                    float(np.mean(ics) / ic_std)
                    if ic_std > MINIMUM_NUMERICAL_SCALE
                    else None
                ),
                "hit_ratio": float(np.mean(hits[signal_id])) if hits[signal_id] else 0.0,
                "mean_turnover": float(np.mean(turnovers[signal_id])) if turnovers[signal_id] else 0.0,
                "simulated_ir": _ratio(
                    float(np.mean(active_returns)),
                    float(np.std(active_returns, ddof=1)) if active_returns.size > 1 else 0.0,
                    periods_per_year,
                ),
                "observations": int(ics.size),
            }
        )

    return_correlations: dict[str, dict[str, float | None]] = {}
    for signal_id in signal_ids:
        return_correlations[signal_id] = {}
        for other_id in signal_ids:
            return_correlations[signal_id][other_id] = _correlation(
                np.asarray(return_streams[signal_id]),
                np.asarray(return_streams[other_id]),
            )

    chart = [
        {
            "timestamp": str(timestamp),
            "benchmark": float(benchmark_stream[index]),
            **{
                signal_id: float(return_streams[signal_id][index])
                for signal_id in signal_ids
            },
        }
        for index, timestamp in enumerate(
            sorted(data["timestamp"].unique().tolist())
        )
    ]
    return {
        "sample_notice": sample_notice
        or "Deterministic synthetic daily data for demonstration; not observed market data.",
        "periods_per_year": periods_per_year,
        "periods": len(chart),
        "assets": sorted(data["asset"].unique().tolist()),
        "signals": summaries,
        "return_correlations": return_correlations,
        "timeline": chart,
    }


def _performance_metrics(
    net_returns: np.ndarray,
    active_returns: np.ndarray,
    turnovers: np.ndarray,
    periods_per_year: int = DEFAULT_PERIODS_PER_YEAR,
) -> dict[str, float | None]:
    net_std = float(np.std(net_returns, ddof=1)) if net_returns.size > 1 else 0.0
    active_std = float(np.std(active_returns, ddof=1)) if active_returns.size > 1 else 0.0
    equity = np.cumprod(1.0 + net_returns)
    peaks = np.maximum.accumulate(np.concatenate(([1.0], equity)))[1:]
    drawdowns = equity / peaks - 1.0 if equity.size else np.array([], dtype=float)
    return {
        "net_return": float(np.prod(1.0 + net_returns) - 1.0),
        "annualized_volatility": float(net_std * np.sqrt(periods_per_year)),
        "annualized_sharpe": _ratio(float(np.mean(net_returns)), net_std, periods_per_year),
        "annualized_ir": _ratio(float(np.mean(active_returns)), active_std, periods_per_year),
        "max_drawdown": float(np.min(drawdowns)) if drawdowns.size else 0.0,
        "mean_turnover": float(np.mean(turnovers)) if turnovers.size else 0.0,
        "periods": int(net_returns.size),
    }


def run_simulation(
    strategy: str,
    top_n: int,
    latency_bars: int,
    transaction_cost_bps: float,
    panel: pd.DataFrame | None = None,
    periods_per_year: int = DEFAULT_PERIODS_PER_YEAR,
    sample_notice: str | None = None,
) -> dict[str, Any]:
    data = panel if panel is not None else build_sample_panel()
    dates = sorted(data["timestamp"].unique().tolist())
    split_index = int(len(dates) * 0.7)
    if split_index + latency_bars >= len(dates):
        raise ValueError("The latency setting leaves no held-out simulation periods.")

    training = data[data["timestamp"].isin(dates[:split_index])]
    training_metrics = evaluate_signals(
        training,
        periods_per_year=periods_per_year,
    )["signals"]
    ranked = sorted(training_metrics, key=lambda item: item["mean_ic"], reverse=True)
    if strategy == "best_signal":
        selected = ranked[:1]
    elif strategy == "equal_weight":
        selected = ranked
    else:
        selected = ranked[:top_n]
    selected_ids = [item["signal_id"] for item in selected]

    dates, forecast_rows, return_rows, _, benchmark_rows = _panel_arrays(data)
    signal_columns = _signal_columns(data)
    selected_columns = [signal_columns.index(signal_id) for signal_id in selected_ids]
    forecast_matrix = np.stack(forecast_rows)
    return_matrix = np.stack(return_rows)

    def simulate(delay: int, cost_bps: float) -> tuple[dict[str, float | None], list[dict[str, float | str]]]:
        portfolio_returns: list[float] = []
        active_returns: list[float] = []
        turnover_values: list[float] = []
        timeline: list[dict[str, float | str]] = []
        previous_weights: np.ndarray | None = None

        for period_index in range(split_index + delay, len(dates)):
            decision_index = period_index - delay
            combined_forecast = np.mean(
                forecast_matrix[decision_index][:, selected_columns], axis=1
            )
            weights = _weights_from_forecast(combined_forecast)
            turnover = float(
                0.5 * np.sum(np.abs(weights))
                if previous_weights is None
                else 0.5 * np.sum(np.abs(weights - previous_weights))
            )
            previous_weights = weights
            gross_return = float(np.dot(weights, return_matrix[period_index]))
            cost = turnover * cost_bps / 10_000.0
            net_return = gross_return - cost
            benchmark_return = float(benchmark_rows[period_index])
            active_return = net_return - benchmark_return
            portfolio_returns.append(net_return)
            active_returns.append(active_return)
            turnover_values.append(turnover)
            timeline.append(
                {
                    "timestamp": dates[period_index],
                    "equity": float(np.prod(1.0 + np.asarray(portfolio_returns))),
                    "portfolio_return": net_return,
                    "benchmark_return": benchmark_return,
                }
            )

        return (
            _performance_metrics(
                np.asarray(portfolio_returns),
                np.asarray(active_returns),
                np.asarray(turnover_values),
                periods_per_year,
            ),
            timeline,
        )

    unconstrained, _ = simulate(delay=0, cost_bps=0.0)
    constrained, timeline = simulate(
        delay=latency_bars,
        cost_bps=transaction_cost_bps,
    )
    baseline_ir = unconstrained["annualized_ir"]
    constrained_ir = constrained["annualized_ir"]
    retention = (
        float(constrained_ir / baseline_ir * 100.0)
        if baseline_ir is not None and baseline_ir > 0 and constrained_ir is not None
        else None
    )
    return {
        "sample_notice": sample_notice
        or "Synthetic sample only. Latency is expressed in daily bars; this is not millisecond execution data.",
        "strategy": strategy,
        "selected_signals": [
            {
                "signal_id": item["signal_id"],
                "name": item["name"],
                "training_mean_ic": item["mean_ic"],
            }
            for item in selected
        ],
        "training_periods": split_index,
        "test_periods": len(timeline),
        "latency_bars": latency_bars,
        "transaction_cost_bps": transaction_cost_bps,
        "unconstrained": unconstrained,
        "constrained": constrained,
        "ir_retention_pct": retention,
        "timeline": timeline,
        "assumptions": [
            "Signals are ranked using only the first 70% of the sample; reported simulation metrics use the later 30%.",
            "The simulation uses equal-weight, market-neutral asset positions; the active dataset's source and frequency are shown above.",
            "Latency is modeled as a whole-number delay in dataset bars; no intrabar fills, spread, or market impact are modeled.",
            f"Annualized metrics assume {periods_per_year} dataset periods per year.",
            "Transaction costs are a configurable basis-point charge on one-way portfolio turnover.",
            "The initial portfolio is treated as cash, so its first allocation incurs one-way turnover.",
        ],
    }


def _panel_arrays(
    panel: pd.DataFrame,
) -> tuple[list[str], list[np.ndarray], list[np.ndarray], list[np.ndarray], np.ndarray]:
    dates: list[str] = []
    forecasts: list[np.ndarray] = []
    returns: list[np.ndarray] = []
    benchmarks: list[np.ndarray] = []
    for timestamp, group in panel.groupby("timestamp", sort=True):
        ordered = group.sort_values("asset")
        dates.append(str(timestamp))
        forecasts.append(ordered[_signal_columns(panel)].to_numpy(dtype=float))
        returns.append(ordered["forward_return"].to_numpy(dtype=float))
        benchmarks.append(ordered["benchmark_return"].to_numpy(dtype=float))
    benchmark_rows = np.asarray(
        [float(values[0]) for values in benchmarks],
        dtype=float,
    )
    return dates, forecasts, returns, benchmarks, benchmark_rows
