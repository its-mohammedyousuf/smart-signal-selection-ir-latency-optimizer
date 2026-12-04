from __future__ import annotations

import re
from io import StringIO

import numpy as np
import pandas as pd


PANEL_COLUMNS = {"timestamp", "asset", "forward_return", "benchmark_return"}
MAX_UPLOAD_ROWS = 50_000
MAX_SIGNAL_COLUMNS = 32
MAX_UPLOAD_COLUMNS = MAX_SIGNAL_COLUMNS + len(PANEL_COLUMNS)


def _column_id(value: object) -> str:
    normalized = re.sub(r"[^a-z0-9]+", "_", str(value).strip().lower()).strip("_")
    aliases = {
        "date": "timestamp",
        "datetime": "timestamp",
        "symbol": "asset",
        "stock": "asset",
        "ticker": "asset",
    }
    return aliases.get(normalized, normalized)


def _normalize_headers(frame: pd.DataFrame) -> pd.DataFrame:
    columns = [_column_id(column) for column in frame.columns]
    if not all(columns) or len(columns) != len(set(columns)):
        raise ValueError("CSV headers must be present and unique after normalization.")
    normalized = frame.copy()
    normalized.columns = columns
    return normalized


def _normalize_timestamps(values: pd.Series) -> pd.Series:
    timestamps = pd.to_datetime(values, errors="coerce", utc=True)
    if timestamps.isna().any():
        raise ValueError("Every row must have a valid date or timestamp.")
    return timestamps.dt.strftime("%Y-%m-%d")


def _normalize_assets(values: pd.Series) -> pd.Series:
    assets = values.astype("string").str.strip().str.upper()
    if assets.isna().any() or assets.eq("").any():
        raise ValueError("Every row must have a non-empty asset or ticker.")
    return assets.astype(str)


def infer_periods_per_year(panel: pd.DataFrame) -> int:
    dates = pd.to_datetime(panel["timestamp"], errors="coerce").dropna().drop_duplicates().sort_values()
    if len(dates) < 2:
        return 252
    median_gap = float(dates.diff().dropna().dt.total_seconds().median() / 86_400)
    if median_gap <= 4:
        return 252
    if median_gap <= 10:
        return 52
    if median_gap <= 45:
        return 12
    return 1


def normalize_signal_panel(frame: pd.DataFrame) -> pd.DataFrame:
    if frame.empty:
        raise ValueError("The CSV must contain at least one data row.")
    if len(frame) > MAX_UPLOAD_ROWS:
        raise ValueError(f"CSV exceeds the {MAX_UPLOAD_ROWS:,}-row limit.")

    data = _normalize_headers(frame)
    missing = PANEL_COLUMNS.difference(data.columns)
    if missing:
        raise ValueError(
            "Signal-panel CSV is missing required columns: "
            + ", ".join(sorted(missing))
            + "."
        )

    signal_columns = [column for column in data.columns if column not in PANEL_COLUMNS]
    if not signal_columns:
        raise ValueError("Signal-panel CSV must include at least one forecast column.")
    if len(signal_columns) > MAX_SIGNAL_COLUMNS:
        raise ValueError(f"Signal-panel CSV supports at most {MAX_SIGNAL_COLUMNS} forecast columns.")

    normalized = pd.DataFrame(
        {
            "timestamp": _normalize_timestamps(data["timestamp"]),
            "asset": _normalize_assets(data["asset"]),
        }
    )
    for column in ("forward_return", "benchmark_return", *signal_columns):
        values = pd.to_numeric(data[column], errors="coerce")
        if values.isna().any() or not np.isfinite(values.to_numpy(dtype=float)).all():
            raise ValueError(f"Column '{column}' must contain only finite numeric values.")
        normalized[column] = values.astype(float)

    if (normalized[["forward_return", "benchmark_return"]] <= -1).any().any():
        raise ValueError("Returns must be greater than -1.0 (a -100% loss).")
    if normalized.duplicated(["timestamp", "asset"]).any():
        raise ValueError("Signal-panel CSV cannot contain duplicate date and asset rows.")
    if normalized.groupby("timestamp")["asset"].nunique().lt(2).any():
        raise ValueError("Each signal-panel date must contain at least two distinct assets.")
    benchmark_ranges = normalized.groupby("timestamp")["benchmark_return"].agg(["min", "max"])
    if not np.isclose(
        benchmark_ranges["min"].to_numpy(),
        benchmark_ranges["max"].to_numpy(),
        rtol=1e-9,
        atol=1e-12,
    ).all():
        raise ValueError("Benchmark return must be the same across all assets on each date.")

    ordered_columns = ["timestamp", "asset", "forward_return", "benchmark_return", *signal_columns]
    normalized = normalized[ordered_columns].sort_values(["timestamp", "asset"]).reset_index(drop=True)
    normalized.attrs["periods_per_year"] = infer_periods_per_year(normalized)
    return normalized


def normalize_ohlcv(frame: pd.DataFrame) -> pd.DataFrame:
    if frame.empty:
        raise ValueError("The CSV must contain at least one data row.")
    if len(frame) > MAX_UPLOAD_ROWS:
        raise ValueError(f"CSV exceeds the {MAX_UPLOAD_ROWS:,}-row limit.")

    data = _normalize_headers(frame)
    required = {"timestamp", "asset", "open", "high", "low", "close", "volume"}
    missing = required.difference(data.columns)
    if missing:
        raise ValueError(
            "OHLCV CSV is missing required columns: "
            + ", ".join(sorted(missing))
            + "."
        )

    normalized = pd.DataFrame(
        {
            "timestamp": _normalize_timestamps(data["timestamp"]),
            "asset": _normalize_assets(data["asset"]),
        }
    )
    for column in ("open", "high", "low", "close", "volume"):
        values = pd.to_numeric(
            data[column].astype(str).str.replace(",", "", regex=False).str.replace("$", "", regex=False),
            errors="coerce",
        )
        if values.isna().any() or not np.isfinite(values.to_numpy(dtype=float)).all():
            raise ValueError(f"OHLCV column '{column}' must contain only finite numeric values.")
        normalized[column] = values.astype(float)

    prices = normalized[["open", "high", "low", "close"]]
    if (prices <= 0).any().any():
        raise ValueError("OHLC prices must be greater than zero.")
    if (normalized["volume"] < 0).any():
        raise ValueError("Volume cannot be negative.")
    if (
        (normalized["high"] < prices[["open", "low", "close"]].max(axis=1)).any()
        or (normalized["low"] > prices[["open", "high", "close"]].min(axis=1)).any()
    ):
        raise ValueError("Each OHLC row must have high >= open/low/close and low <= open/close.")
    if normalized.duplicated(["timestamp", "asset"]).any():
        raise ValueError("OHLCV CSV cannot contain duplicate date and asset rows.")

    normalized = normalized.sort_values(["asset", "timestamp"]).reset_index(drop=True)
    groups = normalized.groupby("asset", sort=False)["close"]
    normalized["momentum_1p"] = groups.pct_change(fill_method=None)
    normalized["reversal_1p"] = -normalized["momentum_1p"]
    normalized["trend_4p"] = normalized.groupby("asset", sort=False)["close"].transform(
        lambda close: close / close.rolling(window=4, min_periods=2).mean() - 1
    )
    normalized["forward_return"] = normalized.groupby("asset", sort=False)["close"].transform(
        lambda close: close.shift(-1) / close - 1
    )

    panel = normalized.dropna(
        subset=["momentum_1p", "reversal_1p", "trend_4p", "forward_return"]
    ).copy()
    panel["benchmark_return"] = panel.groupby("timestamp")["forward_return"].transform("mean")
    panel = panel[
        [
            "timestamp",
            "asset",
            "forward_return",
            "benchmark_return",
            "momentum_1p",
            "trend_4p",
            "reversal_1p",
        ]
    ].sort_values(["timestamp", "asset"]).reset_index(drop=True)
    if panel.empty:
        raise ValueError("OHLCV data needs enough consecutive observations to derive forecasts and forward returns.")
    if panel.groupby("timestamp")["asset"].nunique().lt(2).any():
        raise ValueError("Each usable OHLCV date must contain at least two distinct assets.")
    panel.attrs["periods_per_year"] = infer_periods_per_year(panel)
    return panel


def parse_uploaded_csv(content: str, dataset_format: str) -> pd.DataFrame:
    try:
        frame = pd.read_csv(StringIO(content))
    except pd.errors.EmptyDataError as error:
        raise ValueError("The uploaded file is empty.") from error
    except pd.errors.ParserError as error:
        raise ValueError(f"Could not parse CSV: {error}") from error

    if len(frame.columns) > MAX_UPLOAD_COLUMNS:
        raise ValueError(f"CSV supports at most {MAX_UPLOAD_COLUMNS} columns.")
    if dataset_format == "signal_panel":
        return normalize_signal_panel(frame)
    if dataset_format == "ohlcv":
        return normalize_ohlcv(frame)
    raise ValueError("Dataset format must be 'signal_panel' or 'ohlcv'.")
