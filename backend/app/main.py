from __future__ import annotations

import os
from contextlib import asynccontextmanager
from io import StringIO
from typing import Any, Literal
from uuid import uuid4

import pandas as pd
from fastapi import FastAPI, HTTPException, Response
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from app.metrics import evaluate_signals, run_simulation
from app.sample_data import build_sample_panel
from app.storage import delete_experiment, initialize_database, list_experiments, save_experiment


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


@app.get("/api/v1/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "ir-latency-optimizer-api"}


@app.get("/api/v1/overview")
def overview() -> dict[str, Any]:
    return evaluate_signals()


@app.get("/api/v1/signals")
def signals() -> dict[str, Any]:
    return evaluate_signals()


@app.get("/api/v1/sample.csv")
def sample_csv() -> Response:
    csv_content = build_sample_panel().to_csv(index=False)
    return Response(
        content=csv_content,
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="ir_optimizer_sample.csv"'},
    )


@app.post("/api/v1/experiments", status_code=201)
def create_experiment(request: ExperimentRequest) -> dict[str, Any]:
    try:
        result = run_simulation(
            strategy=request.strategy,
            top_n=request.top_n,
            latency_bars=request.latency_bars,
            transaction_cost_bps=request.transaction_cost_bps,
        )
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error

    experiment_id = str(uuid4())
    configuration = request.model_dump()
    return save_experiment(experiment_id, configuration, result)


@app.get("/api/v1/experiments")
def experiments() -> list[dict[str, Any]]:
    return list_experiments()


@app.delete("/api/v1/experiments/{experiment_id}", status_code=204)
def remove_experiment(experiment_id: str) -> Response:
    if not delete_experiment(experiment_id):
        raise HTTPException(status_code=404, detail="Experiment not found.")
    return Response(status_code=204)
