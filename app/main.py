"""Application factory. Run: uvicorn app.main:create_app --factory"""

import logging
import time
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, Response
from fastapi.concurrency import run_in_threadpool
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError

from app.classifier import TopicClassifier
from app.config import Settings, get_settings
from app.database import make_engine, make_session_factory
from app.errors import AppError
from app.routers import auth, experiments, predictions, service
from app.services.predictions import log_request

logger = logging.getLogger(__name__)

DESCRIPTION = """
Service of the course project "LLM-based multi-agent system for generating and checking
math problems". It predicts the **topic of a math problem** and shows the results of the
experiments behind the model.

**Authorization.** Get a token with `POST /auth/token` (or the *Authorize* button) and send it
as `Authorization: Bearer <token>`. `DELETE /history` also requires administrator rights.
"""


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        engine = make_engine(settings.database_url)
        app.state.settings = settings
        app.state.session_factory = make_session_factory(engine)
        app.state.classifier = TopicClassifier.load(settings.artifacts_dir)
        yield
        engine.dispose()

    app = FastAPI(
        title="Math Problem Topic API", version="1.0.0", description=DESCRIPTION, lifespan=lifespan
    )
    for module in (service, auth, predictions, experiments):
        app.include_router(module.router)

    @app.exception_handler(AppError)
    async def handle_app_error(_: Request, error: AppError) -> JSONResponse:
        headers = {"WWW-Authenticate": "Bearer"} if error.status_code == 401 else None
        return JSONResponse({"detail": error.detail}, error.status_code, headers)

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(_: Request, error: RequestValidationError) -> JSONResponse:
        # The default handler repeats the input, which would leak passwords into responses
        # and fail on text that cannot be encoded.
        detail = [{key: e[key] for key in ("type", "loc", "msg")} for e in error.errors()]
        return JSONResponse({"detail": detail}, 422)

    @app.middleware("http")
    async def measure_forward(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        if request.method != "POST" or request.url.path != "/forward":
            return await call_next(request)
        start = time.perf_counter()
        status_code = 500
        try:
            response = await call_next(request)
            status_code = response.status_code
            return response
        finally:
            duration_ms = (time.perf_counter() - start) * 1000
            await run_in_threadpool(_save_request_log, app, status_code, duration_ms)

    return app


def _save_request_log(app: FastAPI, status_code: int, duration_ms: float) -> None:
    """Statistics are secondary: a failure here must not break the response."""
    try:
        with app.state.session_factory() as session:
            log_request(session, status_code, duration_ms)
    except SQLAlchemyError:
        logger.exception("Could not save request statistics")
