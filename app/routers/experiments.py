from typing import Annotated

from fastapi import APIRouter, Path, Query

from app.dependencies import SessionDep
from app.schemas import (
    ComparisonResponse,
    ErrorResponse,
    ExperimentListResponse,
    ExperimentMetricsResponse,
    MetricName,
    Split,
)
from app.services import experiments

router = APIRouter(tags=["experiments"])


@router.get("/experiments", summary="Experiments from ML_file.ipynb")
def list_experiments(
    session: SessionDep,
    model_type: Annotated[str | None, Query(max_length=50, pattern=r"^[a-z_]+$")] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0, le=1_000_000)] = 0,
) -> ExperimentListResponse:
    return experiments.list_experiments(session, model_type=model_type, limit=limit, offset=offset)


@router.get(
    "/experiments/{experiment_id}/metrics",
    summary="Metrics of one experiment by data split",
    responses={404: {"model": ErrorResponse, "description": "No such experiment"}},
)
def experiment_metrics(
    experiment_id: Annotated[int, Path(ge=1, le=2_147_483_647)], session: SessionDep
) -> ExperimentMetricsResponse:
    return experiments.get_metrics(session, experiment_id)


@router.get(
    "/models/compare",
    summary="Rank experiments by a metric",
    responses={404: {"model": ErrorResponse, "description": "Nothing to compare"}},
)
def compare_models(
    session: SessionDep, metric: MetricName = MetricName.MACRO_F1, split: Split = Split.TEST
) -> ComparisonResponse:
    return experiments.compare(session, metric, split)
