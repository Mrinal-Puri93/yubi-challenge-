"""Automated Evaluation & Benchmarking API endpoints."""

import uuid

from fastapi import APIRouter, Body, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.security import require_roles
from app.db.session import get_db
from app.schemas.evaluation import (
    BenchmarkOverviewResponse,
    EvaluationMetricsResponse,
    EvaluationRunCreateRequest,
    EvaluationRunDetailResponse,
    EvaluationRunSummaryResponse,
)
from app.services import evaluation_service

router = APIRouter(prefix="/evaluation", tags=["Evaluation & Benchmarking"])


@router.post(
    "/runs",
    response_model=EvaluationRunDetailResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Execute a reproducible batch benchmark evaluation run",
)
def create_evaluation_run(
    payload: EvaluationRunCreateRequest = Body(default_factory=EvaluationRunCreateRequest),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    _principal=Depends(require_roles("admin", "operator")),
) -> EvaluationRunDetailResponse:
    """Run batch evaluation over the synthetic labelled dataset and store metrics."""
    return evaluation_service.run_benchmark_evaluation(db, payload, settings)


@router.get(
    "/runs",
    response_model=list[EvaluationRunSummaryResponse],
    summary="List persisted benchmark evaluation runs",
)
def list_evaluation_runs(
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> list[EvaluationRunSummaryResponse]:
    """List evaluation runs ordered newest first."""
    return evaluation_service.list_evaluation_runs(db, limit=limit, offset=offset)


@router.get(
    "/runs/{run_id}",
    response_model=EvaluationRunDetailResponse,
    summary="Get full sample-level results for a benchmark run",
)
def get_evaluation_run_detail(
    run_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> EvaluationRunDetailResponse:
    """Return run metrics and per-sample ground-truth comparisons."""
    return evaluation_service.get_evaluation_run_detail(db, run_id)


@router.get(
    "/metrics",
    response_model=EvaluationMetricsResponse,
    summary="Get latest evaluation metrics and historical run series",
)
def get_evaluation_metrics(
    db: Session = Depends(get_db),
) -> EvaluationMetricsResponse:
    """Return Precision, Recall, F1, FPR, FNR, detection rate, invariant pass rate, and methodology."""
    return evaluation_service.get_evaluation_metrics(db)


@router.get(
    "/benchmark",
    response_model=BenchmarkOverviewResponse,
    summary="Get benchmark agent, category, and version comparisons",
)
def get_benchmark_overview(
    db: Session = Depends(get_db),
) -> BenchmarkOverviewResponse:
    """Return dataset breakdown and comparative benchmark charts across agents and versions."""
    return evaluation_service.get_benchmark_overview(db)
