from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.dependencies import ClassifierDep, SessionDep, require_admin
from app.schemas import (
    DeleteHistoryResponse,
    ErrorResponse,
    ForwardRequest,
    ForwardResponse,
    HistoryResponse,
    ModelVersion,
    StatsResponse,
)
from app.services import predictions

router = APIRouter(tags=["predictions"])


@router.post("/forward", summary="Predict the topic of a problem")
def forward(
    body: ForwardRequest, session: SessionDep, classifier: ClassifierDep
) -> ForwardResponse:
    return predictions.predict(session, classifier, body.text)


@router.get(
    "/history",
    summary="Saved predictions, newest first",
    responses={400: {"model": ErrorResponse, "description": "Unknown topic or wrong dates"}},
)
def history(
    session: SessionDep,
    classifier: ClassifierDep,
    topic: Annotated[str | None, Query(examples=["Geometry"])] = None,
    min_confidence: Annotated[float | None, Query(ge=0, le=1)] = None,
    date_from: Annotated[date | None, Query(description="UTC date, inclusive")] = None,
    date_to: Annotated[date | None, Query(description="UTC date, inclusive")] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0, le=1_000_000)] = 0,
) -> HistoryResponse:
    return predictions.get_history(
        session,
        known_topics=classifier.info.topics,
        topic=topic,
        min_confidence=min_confidence,
        date_from=date_from,
        date_to=date_to,
        limit=limit,
        offset=offset,
    )


@router.delete(
    "/history",
    summary="Delete all saved predictions (JWT, administrators only)",
    dependencies=[Depends(require_admin)],
    responses={
        401: {"model": ErrorResponse, "description": "No valid token"},
        403: {"model": ErrorResponse, "description": "Not an administrator"},
    },
)
def delete_history(session: SessionDep) -> DeleteHistoryResponse:
    return predictions.delete_history(session)


@router.get("/stats", summary="Call statistics and response time quantiles of POST /forward")
def stats(session: SessionDep) -> StatsResponse:
    return predictions.get_stats(session)


@router.get("/models", summary="Model versions available in the service")
def models(classifier: ClassifierDep) -> list[ModelVersion]:
    return [ModelVersion(**classifier.info.model_dump(), active=True)]
