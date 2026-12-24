from fastapi import APIRouter
from sqlalchemy import text

from app.dependencies import ClassifierDep, SessionDep
from app.schemas import HealthResponse, InfoResponse

router = APIRouter(tags=["service"])


@router.get("/info", summary="What the service does and which model it uses")
def info(classifier: ClassifierDep) -> InfoResponse:
    return InfoResponse(
        service="Math problem topic classifier",
        description=(
            "Predicts the topic of a math problem from its text. In the project it labels "
            "the problem bank and checks that a generated problem matches the requested topic."
        ),
        input_language="English",
        model=classifier.info,
    )


@router.get("/health", summary="Readiness: the model is loaded and the database responds")
def health(session: SessionDep, _: ClassifierDep) -> HealthResponse:
    session.execute(text("SELECT 1"))
    return HealthResponse(status="ok")
