"""Fixtures. Tests use SQLite by default; set TEST_DATABASE_URL to run them on PostgreSQL.

The schema is created by the real Alembic migrations, so they are tested too.
"""

import os
from collections.abc import Iterator
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from pydantic import SecretStr

from app.config import Settings
from app.database import make_engine, make_session_factory
from app.main import create_app
from app.seed import seed

ADMIN_PASSWORD = "admin-password"
Headers = dict[str, str]


@pytest.fixture
def alembic_config(tmp_path: Path) -> Config:
    config = Config("alembic.ini")
    config.attributes["url"] = os.environ.get(
        "TEST_DATABASE_URL", f"sqlite:///{tmp_path / 'test.db'}"
    )
    return config


@pytest.fixture
def settings(alembic_config: Config) -> Settings:
    return Settings(
        _env_file=None,
        database_url=alembic_config.attributes["url"],
        jwt_secret=SecretStr("test-secret-that-is-at-least-32-characters"),
        admin_username="admin",
        admin_password=SecretStr(ADMIN_PASSWORD),
    )


@pytest.fixture
def client(settings: Settings, alembic_config: Config) -> Iterator[TestClient]:
    command.upgrade(alembic_config, "head")
    engine = make_engine(settings.database_url)
    with make_session_factory(engine)() as session:
        seed(session, settings)
        seed(session, settings)  # a second start must not duplicate anything
    engine.dispose()
    with TestClient(create_app(settings)) as test_client:
        yield test_client
    command.downgrade(alembic_config, "base")


def login(client: TestClient, username: str, password: str) -> Headers:
    response = client.post("/auth/token", data={"username": username, "password": password})
    assert response.status_code == 200
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


@pytest.fixture
def admin(client: TestClient) -> Headers:
    return login(client, "admin", ADMIN_PASSWORD)


@pytest.fixture
def user(client: TestClient) -> Headers:
    body = {"username": "student", "password": "student-password"}
    assert client.post("/auth/register", json=body).status_code == 201
    return login(client, "student", "student-password")
