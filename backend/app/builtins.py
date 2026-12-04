from __future__ import annotations

from pathlib import Path
from typing import Any

import pandas as pd

from app.data_processing import normalize_ohlcv, normalize_signal_panel
from app.sample_data import SIGNAL_NAMES, build_sample_panel


FIXTURE_PATH = Path(__file__).parent / "fixtures" / "uci_dow_jones_index.data"
PANEL_COLUMNS = {"timestamp", "asset", "forward_return", "benchmark_return"}


def _metadata(
    panel: pd.DataFrame,
    *,
    dataset_id: str,
    name: str,
    dataset_format: str,
    source: str,
    source_url: str | None,
    description: str,
    license_name: str,
    periods_per_year: int,
    default_active: bool = False,
) -> dict[str, Any]:
    signal_columns = [column for column in panel.columns if column not in PANEL_COLUMNS]
    return {
        "id": dataset_id,
        "name": name,
        "format": dataset_format,
        "source": source,
        "source_url": source_url,
        "description": description,
        "license": license_name,
        "rows": int(len(panel)),
        "periods": int(panel["timestamp"].nunique()),
        "assets": sorted(panel["asset"].unique().tolist()),
        "signals": [
            {"signal_id": signal, "name": SIGNAL_NAMES.get(signal, signal.replace("_", " ").title())}
            for signal in signal_columns
        ],
        "periods_per_year": periods_per_year,
        "default_active": default_active,
    }


def build_builtin_datasets() -> list[tuple[pd.DataFrame, dict[str, Any]]]:
    source_data = pd.read_csv(FIXTURE_PATH)
    historical_panel = normalize_ohlcv(source_data)
    historical_metadata = _metadata(
        historical_panel,
        dataset_id="uci-dow-jones-2011",
        name="UCI Dow Jones Index · Weekly (2011)",
        dataset_format="ohlcv",
        source="Michael Brown (2013) · UCI Machine Learning Repository · DOI: 10.24432/C5788V",
        source_url="https://doi.org/10.24432/C5788V",
        description=(
            "Historical weekly OHLCV observations for Dow Jones constituent stocks. "
            "Forecasts and next-week returns are derived from close prices; this is a "
            "2011 educational dataset, not current market data."
        ),
        license_name="CC BY 4.0",
        periods_per_year=52,
        default_active=True,
    )

    synthetic_panel = normalize_signal_panel(build_sample_panel())
    synthetic_metadata = _metadata(
        synthetic_panel,
        dataset_id="synthetic-daily-demo",
        name="Synthetic Daily Demonstration",
        dataset_format="synthetic",
        source="Generated locally with a fixed random seed",
        source_url=None,
        description=(
            "Deterministic synthetic daily returns and forecasts. "
            "No values in this dataset are observed market data."
        ),
        license_name="Project-generated sample",
        periods_per_year=252,
    )
    return [
        (historical_panel, historical_metadata),
        (synthetic_panel, synthetic_metadata),
    ]
