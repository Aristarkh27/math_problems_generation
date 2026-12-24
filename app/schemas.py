"""Pydantic models: the public contract of the API."""

from datetime import datetime
from enum import StrEnum
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, Field


def _reject_nul(value: str) -> str:
    if "\x00" in value:  # PostgreSQL cannot store NUL characters in text
        raise ValueError("NUL characters are not allowed")
    return value


class ErrorResponse(BaseModel):
    detail: str


# --- service ---------------------------------------------------------------


class ModelMetrics(BaseModel):
    macro_f1: float
    accuracy: float


class ModelInfo(BaseModel):
    name: str
    version: str
    description: str
    topics: list[str]
    metrics: ModelMetrics = Field(description="Quality on the test split")
    train_size: int
    test_size: int
    sklearn_version: str
    trained_at: datetime


class InfoResponse(BaseModel):
    service: str
    description: str
    input_language: str
    model: ModelInfo


class HealthResponse(BaseModel):
    status: Literal["ok"]


class ModelVersion(ModelInfo):
    active: bool = Field(description="Whether this version serves POST /forward")


# --- auth ------------------------------------------------------------------


class RegisterRequest(BaseModel):
    username: str = Field(
        min_length=3, max_length=50, pattern=r"^[A-Za-z0-9_.-]+$", examples=["student"]
    )
    password: str = Field(min_length=8, max_length=128, examples=["a-long-password"])


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    role: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"  # noqa: S105
    expires_in: int = Field(description="Token lifetime in seconds")


# --- predictions -----------------------------------------------------------


class ForwardRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    text: Annotated[str, AfterValidator(_reject_nul)] = Field(
        min_length=1,
        max_length=10_000,
        description="Problem statement in English; LaTeX is supported",
        examples=["Two fair dice are rolled. What is the probability that the sum is 7?"],
    )


class TopicProbability(BaseModel):
    topic: str
    probability: float


class ForwardResponse(BaseModel):
    id: int = Field(description="Id of the saved prediction in GET /history")
    topic: str
    confidence: float
    probabilities: list[TopicProbability] = Field(description="All topics, most likely first")
    model_version: str
    warning: str | None = Field(
        default=None, description="Set when the input is outside the training data"
    )


class PredictionRecord(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    text: str
    topic: str
    confidence: float
    model_version: str
    created_at: datetime


class HistoryResponse(BaseModel):
    total: int = Field(description="Number of records matching the filters")
    limit: int
    offset: int
    items: list[PredictionRecord]


class DeleteHistoryResponse(BaseModel):
    deleted: int


class LatencyStats(BaseModel):
    mean: float
    p50: float
    p90: float
    p95: float
    p99: float


class TopicCount(BaseModel):
    topic: str
    count: int


class StatsResponse(BaseModel):
    total_requests: int = Field(description="All POST /forward calls")
    successful_requests: int
    failed_requests: int
    latency_ms: LatencyStats | None = Field(
        description="Response time of successful calls; null if there were none"
    )
    topics: list[TopicCount] = Field(description="Predictions currently stored, by topic")


# --- experiments -----------------------------------------------------------


class MetricName(StrEnum):
    MACRO_F1 = "macro_f1"
    ACCURACY = "accuracy"
    MACRO_F1_MATH = "macro_f1_math"


class Split(StrEnum):
    VAL = "val"
    TEST = "test"


class Parameter(BaseModel):
    name: str
    value: str


class ExperimentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    description: str
    model_type: str
    parameters: list[Parameter]
    dataset_version: str
    status: str


class ExperimentListResponse(BaseModel):
    total: int
    limit: int
    offset: int
    items: list[ExperimentResponse]


class MetricResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    split: Split
    name: MetricName
    value: float
    std: float | None = Field(description="Standard deviation over seeds, if there were several")


class ExperimentMetricsResponse(BaseModel):
    experiment_id: int
    experiment_name: str
    metrics: list[MetricResponse]


class ComparisonRow(BaseModel):
    rank: int
    experiment_id: int
    experiment_name: str
    model_type: str
    value: float
    std: float | None


class ComparisonResponse(BaseModel):
    metric: MetricName
    split: Split
    items: list[ComparisonRow] = Field(description="Best first")
