from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.errors import NotFoundError
from app.models import Experiment, ExperimentMetric
from app.schemas import (
    ComparisonResponse,
    ComparisonRow,
    ExperimentListResponse,
    ExperimentMetricsResponse,
    ExperimentResponse,
    MetricName,
    MetricResponse,
    Split,
)


def list_experiments(
    session: Session, *, model_type: str | None, limit: int, offset: int
) -> ExperimentListResponse:
    conditions = [Experiment.model_type == model_type] if model_type is not None else []
    total = session.scalar(select(func.count()).select_from(Experiment).where(*conditions)) or 0
    items = session.scalars(
        select(Experiment).where(*conditions).order_by(Experiment.id).limit(limit).offset(offset)
    )
    return ExperimentListResponse(
        total=total,
        limit=limit,
        offset=offset,
        items=[ExperimentResponse.model_validate(e) for e in items],
    )


def get_metrics(session: Session, experiment_id: int) -> ExperimentMetricsResponse:
    experiment = session.get(Experiment, experiment_id)
    if experiment is None:
        raise NotFoundError("Experiment not found")
    return ExperimentMetricsResponse(
        experiment_id=experiment.id,
        experiment_name=experiment.name,
        metrics=[MetricResponse.model_validate(m) for m in experiment.metrics],
    )


def compare(session: Session, metric: MetricName, split: Split) -> ComparisonResponse:
    rows = session.execute(
        select(Experiment, ExperimentMetric)
        .join(ExperimentMetric)
        .where(ExperimentMetric.name == metric, ExperimentMetric.split == split)
        .order_by(ExperimentMetric.value.desc(), Experiment.id)
    ).all()
    if not rows:
        raise NotFoundError("No experiments have this metric on this split")
    return ComparisonResponse(
        metric=metric,
        split=split,
        items=[
            ComparisonRow(
                rank=rank,
                experiment_id=experiment.id,
                experiment_name=experiment.name,
                model_type=experiment.model_type,
                value=value.value,
                std=value.std,
            )
            for rank, (experiment, value) in enumerate(rows, start=1)
        ],
    )
