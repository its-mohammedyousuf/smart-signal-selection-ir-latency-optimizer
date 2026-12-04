from __future__ import annotations

import os
from contextlib import asynccontextmanager
from typing import Any, Literal
from uuid import uuid4

import pandas as pd
from fastapi import FastAPI, HTTPException, Query, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from app.builtins import build_builtin_datasets
from app.data_processing import parse_uploaded_csv
from app.metrics import evaluate_signals, run_simulation
from app.sample_data import SIGNAL_NAMES, build_sample_panel
from app.storage import (
    activate_dataset,
    delete_dataset,
    delete_experiment,
    get_active_dataset,
    get_dataset,
    initialize_database,
    list_datasets,
    list_experiments,
    register_builtin_datasets,
    save_dataset,
    save_experiment,
)

MAX_UPLOAD_BYTES = 5 * 1024 * 1024
PANEL_COLUMNS = {"timestamp", "asset", "forward_return", "benchmark_return"}


def allowed_frontend_origins() -> list[str]:
    configured_origins = os.environ.get("FRONTEND_ORIGINS", "")
    return [
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        *(
            origin.strip()
            for origin in configured_origins.split(",")
            if origin.strip()
        ),
    ]


@asynccontextmanager
async def lifespan(_: FastAPI):
    initialize_database()
    register_builtin_datasets(build_builtin_datasets())
    yield


app = FastAPI(
    title="IR-Latency Optimizer API",
    description="Local research API for evaluating and simulating predictive signals.",
    version="0.1.0",
    lifespan=lifespan,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_frontend_origins(),
    allow_credentials=False,
    allow_methods=["GET", "POST", "DELETE"],
    allow_headers=["Content-Type"],
)


class ExperimentRequest(BaseModel):
    strategy: Literal["top_n", "best_signal", "equal_weight"] = "top_n"
    top_n: int = Field(default=2, ge=1, le=4)
    latency_bars: int = Field(default=0, ge=0, le=20)
    transaction_cost_bps: float = Field(default=5.0, ge=0, le=100)


def _dataset_metadata(
    dataset_id: str,
    name: str,
    dataset_format: str,
    panel: pd.DataFrame,
) -> dict[str, Any]:
    signal_columns = [column for column in panel.columns if column not in PANEL_COLUMNS]
    return {
        "id": dataset_id,
        "name": name,
        "format": dataset_format,
        "source": "Visitor-uploaded CSV",
        "source_url": None,
        "description": (
            "Shared upload for this public demonstration. Signal-panel returns must be decimal "
            "fractions; OHLCV signals and next-period returns are derived from close prices."
        ),
        "license": "Uploader must have rights to share this data publicly",
        "rows": int(len(panel)),
        "periods": int(panel["timestamp"].nunique()),
        "assets": sorted(panel["asset"].unique().tolist()),
        "signals": [
            {
                "signal_id": signal,
                "name": SIGNAL_NAMES.get(signal, signal.replace("_", " ").title()),
            }
            for signal in signal_columns
        ],
        "periods_per_year": int(panel.attrs.get("periods_per_year", 252)),
    }


async def _read_csv_body(request: Request) -> str:
    chunks: list[bytes] = []
    total_bytes = 0
    async for chunk in request.stream():
        total_bytes += len(chunk)
        if total_bytes > MAX_UPLOAD_BYTES:
            raise HTTPException(
                status_code=413,
                detail=f"CSV uploads are limited to {MAX_UPLOAD_BYTES // (1024 * 1024)} MB.",
            )
        chunks.append(chunk)
    try:
        return b"".join(chunks).decode("utf-8-sig")
    except UnicodeDecodeError as error:
        raise HTTPException(status_code=422, detail="CSV must be encoded as UTF-8.") from error


def _active_panel() -> tuple[pd.DataFrame, dict[str, Any]]:
    try:
        return get_active_dataset()
    except RuntimeError as error:
        raise HTTPException(status_code=503, detail=str(error)) from error


@app.get("/api/v1/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "ir-latency-optimizer-api"}


@app.get("/api/v1/overview")
def overview() -> dict[str, Any]:
    panel, dataset = _active_panel()
    return {
        **evaluate_signals(
            panel,
            periods_per_year=dataset["periods_per_year"],
            sample_notice=dataset["description"],
        ),
        "dataset": dataset,
    }


@app.get("/api/v1/signals")
def signals() -> dict[str, Any]:
    return overview()


@app.get("/api/v1/sample.csv")
def sample_csv() -> Response:
    csv_content = build_sample_panel().to_csv(index=False)
    return Response(
        content=csv_content,
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="ir_optimizer_sample.csv"'},
    )


@app.get("/api/v1/datasets")
def datasets() -> dict[str, Any]:
    items = list_datasets()
    active = next((item["id"] for item in items if item["is_active"]), None)
    return {"active_dataset_id": active, "datasets": items}


@app.get("/api/v1/datasets/{dataset_id}")
def dataset_detail(dataset_id: str) -> dict[str, Any]:
    record = get_dataset(dataset_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Dataset not found.")
    panel, metadata = record
    return {**metadata, "preview": panel.head(8).to_dict(orient="records")}


@app.get("/api/v1/datasets/{dataset_id}/csv")
def dataset_csv(dataset_id: str) -> Response:
    record = get_dataset(dataset_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Dataset not found.")
    panel, metadata = record
    return Response(
        content=panel.to_csv(index=False),
        media_type="text/csv",
        headers={
            "Content-Disposition": (
                f'attachment; filename="{metadata["id"]}_signal_panel.csv"'
            )
        },
    )


@app.post("/api/v1/datasets", status_code=201)
async def upload_dataset(
    request: Request,
    name: str = Query(min_length=1, max_length=80),
    dataset_format: Literal["signal_panel", "ohlcv"] = Query(alias="format"),
) -> dict[str, Any]:
    dataset_name = name.strip()
    if not dataset_name:
        raise HTTPException(status_code=422, detail="Dataset name cannot be blank.")

    content = await _read_csv_body(request)
    try:
        panel = parse_uploaded_csv(content, dataset_format)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error

    dataset_id = str(uuid4())
    metadata = _dataset_metadata(dataset_id, dataset_name, dataset_format, panel)
    try:
        return save_dataset(panel, metadata)
    except ValueError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error


@app.post("/api/v1/datasets/{dataset_id}/activate")
def activate_dataset_route(dataset_id: str) -> dict[str, Any]:
    if not activate_dataset(dataset_id):
        raise HTTPException(status_code=404, detail="Dataset not found.")
    _, metadata = _active_panel()
    return metadata


@app.delete("/api/v1/datasets/{dataset_id}", status_code=204)
def remove_dataset(dataset_id: str) -> Response:
    try:
        deleted = delete_dataset(dataset_id)
    except ValueError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error
    if not deleted:
        raise HTTPException(status_code=404, detail="Dataset not found.")
    return Response(status_code=204)


@app.post("/api/v1/experiments", status_code=201)
def create_experiment(request: ExperimentRequest) -> dict[str, Any]:
    panel, dataset = _active_panel()
    try:
        result = run_simulation(
            strategy=request.strategy,
            top_n=request.top_n,
            latency_bars=request.latency_bars,
            transaction_cost_bps=request.transaction_cost_bps,
            panel=panel,
            periods_per_year=dataset["periods_per_year"],
            sample_notice=dataset["description"],
        )
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error

    experiment_id = str(uuid4())
    configuration = request.model_dump()
    configuration["dataset_id"] = dataset["id"]
    configuration["dataset_name"] = dataset["name"]
    return save_experiment(experiment_id, configuration, result)


@app.get("/api/v1/experiments")
def experiments() -> list[dict[str, Any]]:
    return list_experiments()


@app.delete("/api/v1/experiments/{experiment_id}", status_code=204)
def remove_experiment(experiment_id: str) -> Response:
    if not delete_experiment(experiment_id):
        raise HTTPException(status_code=404, detail="Experiment not found.")
    return Response(status_code=204)
