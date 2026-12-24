"""Create the administrator and load experiment results. Safe to run on every start.

Usage: python -m app.seed
"""

from pathlib import Path

from pydantic import BaseModel, TypeAdapter
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.database import make_engine, make_session_factory
from app.models import Experiment, ExperimentMetric, Role, User
from app.schemas import MetricResponse, Parameter
from app.services.auth import register

EXPERIMENTS_FILE = Path(__file__).with_name("experiments.json")


class ExperimentSeed(BaseModel):
    name: str
    description: str
    model_type: str
    parameters: list[Parameter]
    dataset_version: str
    status: str
    metrics: list[MetricResponse]


def seed(session: Session, settings: Settings) -> None:
    admin = select(User).where(User.username == settings.admin_username)
    if session.scalar(admin) is None:
        password = settings.admin_password.get_secret_value()
        register(session, settings.admin_username, password, Role.ADMIN)

    existing = set(session.scalars(select(Experiment.name)))
    seeds = TypeAdapter(list[ExperimentSeed]).validate_json(EXPERIMENTS_FILE.read_bytes())
    for item in seeds:
        if item.name in existing:
            continue
        data = item.model_dump(exclude={"metrics"})
        metrics = [ExperimentMetric(**m.model_dump()) for m in item.metrics]
        session.add(Experiment(**data, metrics=metrics))
    session.commit()


def main() -> None:
    settings = get_settings()
    engine = make_engine(settings.database_url)
    with make_session_factory(engine)() as session:
        seed(session, settings)
    engine.dispose()


if __name__ == "__main__":
    main()
