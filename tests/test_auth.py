from datetime import timedelta

import jwt
import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.models import utc_now
from tests.conftest import Headers


def test_registered_user_can_log_in(client: TestClient, user: Headers) -> None:
    me = client.get("/auth/me", headers=user).json()
    assert me["username"] == "student"
    assert me["role"] == "user"


def test_username_must_be_unique(client: TestClient, user: Headers) -> None:
    body = {"username": "student", "password": "another-password"}
    assert client.post("/auth/register", json=body).status_code == 409


def test_password_is_not_repeated_in_errors(client: TestClient) -> None:
    response = client.post("/auth/register", json={"username": "x", "password": "secret1"})
    assert response.status_code == 422
    assert "secret1" not in response.text


@pytest.mark.parametrize("username", ["admin", "nobody", "nul\x00"])
def test_wrong_credentials(client: TestClient, username: str) -> None:
    response = client.post("/auth/token", data={"username": username, "password": "wrong"})
    assert response.status_code == 401
    assert response.headers["WWW-Authenticate"] == "Bearer"


def test_delete_history_without_token(client: TestClient) -> None:
    assert client.delete("/history").status_code == 401


def test_delete_history_with_bad_tokens(client: TestClient, settings: Settings) -> None:
    secret = settings.jwt_secret.get_secret_value()
    expired = {"sub": "1", "exp": utc_now() - timedelta(minutes=1)}
    valid = {"sub": "1", "exp": utc_now() + timedelta(minutes=1)}
    tokens = [
        "garbage",
        jwt.encode(expired, secret, "HS256"),
        jwt.encode(valid, "another-secret-that-is-32-characters-long", "HS256"),
        jwt.encode({**valid, "sub": "999999"}, secret, "HS256"),
    ]
    for token in tokens:
        response = client.delete("/history", headers={"Authorization": f"Bearer {token}"})
        assert response.status_code == 401


def test_delete_history_requires_admin(client: TestClient, user: Headers) -> None:
    assert client.delete("/history", headers=user).status_code == 403
