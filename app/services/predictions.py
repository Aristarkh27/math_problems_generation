import math
from datetime import UTC, date, datetime, time

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.classifier import TopicClassifier
from app.errors import BadRequestError
from app.models import Prediction, RequestLog
from app.schemas import (
    DeleteHistoryResponse,
    ForwardResponse,
    HistoryResponse,
    LatencyStats,
    PredictionRecord,
    StatsResponse,
    TopicCount,
)


def predict(session: Session, classifier: TopicClassifier, text: str) -> ForwardResponse:
    probabilities = classifier.predict(text)
    best = probabilities[0]
    record = Prediction(
        text=text,
        topic=best.topic,
        confidence=best.probability,
        model_version=classifier.info.version,
    )
    session.add(record)
    session.commit()
    return ForwardResponse(
        id=record.id,
        topic=best.topic,
        confidence=best.probability,
        probabilities=probabilities,
        model_version=record.model_version,
        warning=classifier.warning_for(text),
    )


def get_history(
    session: Session,
    *,
    known_topics: list[str],
    topic: str | None,
    min_confidence: float | None,
    date_from: date | None,
    date_to: date | None,
    limit: int,
    offset: int,
) -> HistoryResponse:
    if topic is not None and topic not in known_topics:
        raise BadRequestError(f"Unknown topic. Available: {', '.join(known_topics)}")
    if date_from and date_to and date_from > date_to:
        raise BadRequestError("date_from must not be later than date_to")

    conditions = []
    if topic is not None:
        conditions.append(Prediction.topic == topic)
    if min_confidence is not None:
        conditions.append(Prediction.confidence >= min_confidence)
    if date_from is not None:
        conditions.append(Prediction.created_at >= datetime.combine(date_from, time.min, UTC))
    if date_to is not None:  # the whole last day is included
        conditions.append(Prediction.created_at <= datetime.combine(date_to, time.max, UTC))

    total = session.scalar(select(func.count()).select_from(Prediction).where(*conditions)) or 0
    records = session.scalars(
        select(Prediction)
        .where(*conditions)
        .order_by(Prediction.id.desc())
        .limit(limit)
        .offset(offset)
    )
    return HistoryResponse(
        total=total,
        limit=limit,
        offset=offset,
        items=[PredictionRecord.model_validate(r) for r in records],
    )


def delete_history(session: Session) -> DeleteHistoryResponse:
    deleted = len(session.scalars(delete(Prediction).returning(Prediction.id)).all())
    session.commit()
    return DeleteHistoryResponse(deleted=deleted)


def log_request(session: Session, status_code: int, duration_ms: float) -> None:
    session.add(RequestLog(status_code=status_code, duration_ms=duration_ms))
    session.commit()


def get_stats(session: Session) -> StatsResponse:
    total = session.scalar(select(func.count()).select_from(RequestLog)) or 0
    success = RequestLog.status_code < 400
    successful, mean = session.execute(
        select(func.count(), func.avg(RequestLog.duration_ms)).where(success)
    ).one()

    def quantile(q: float) -> float:
        """Nearest-rank quantile, computed by the database without loading all rows."""
        position = math.ceil(q * successful) - 1
        value = session.scalar(
            select(RequestLog.duration_ms)
            .where(success)
            .order_by(RequestLog.duration_ms)
            .offset(position)
            .limit(1)
        )
        return round(value or 0.0, 2)

    latency = None
    if successful:
        latency = LatencyStats(
            mean=round(mean, 2),
            p50=quantile(0.5),
            p90=quantile(0.9),
            p95=quantile(0.95),
            p99=quantile(0.99),
        )
    count = func.count()
    topics = session.execute(
        select(Prediction.topic, count)
        .group_by(Prediction.topic)
        .order_by(count.desc(), Prediction.topic)
    )
    return StatsResponse(
        total_requests=total,
        successful_requests=successful,
        failed_requests=total - successful,
        latency_ms=latency,
        topics=[TopicCount(topic=t, count=c) for t, c in topics],
    )
