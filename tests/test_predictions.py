import pytest
from fastapi.testclient import TestClient

from app.models import utc_now
from tests.conftest import Headers

DICE = "Two fair dice are rolled. What is the probability that the sum is 7?"
MODULO = r"Find the remainder when $2^{10}$ is divided by $7$, i.e. $2^{10} \pmod{7}$."


def test_info(client: TestClient) -> None:
    response = client.get("/info")
    assert response.status_code == 200
    model = response.json()["model"]
    assert len(model["topics"]) == 8
    assert model["metrics"]["macro_f1"] > 0.8


def test_health(client: TestClient) -> None:
    assert client.get("/health").json() == {"status": "ok"}


def test_main_scenario(client: TestClient, admin: Headers) -> None:
    prediction = client.post("/forward", json={"text": DICE})
    assert prediction.status_code == 200
    body = prediction.json()
    assert body["topic"] == "Counting & Probability"
    assert body["warning"] is None
    assert sum(p["probability"] for p in body["probabilities"]) == pytest.approx(1, abs=1e-4)
    assert body["probabilities"][0]["topic"] == body["topic"]

    record = client.get("/history").json()["items"][0]
    assert (record["id"], record["text"], record["topic"]) == (body["id"], DICE, body["topic"])

    assert client.delete("/history", headers=admin).json() == {"deleted": 1}
    assert client.get("/history").json()["total"] == 0


@pytest.mark.parametrize(
    "body", [{}, {"text": ""}, {"text": "   "}, {"text": 5}, {"text": "x" * 10_001}, {"text": "\0"}]
)
def test_forward_validation(client: TestClient, body: dict[str, object]) -> None:
    assert client.post("/forward", json=body).status_code == 422


def test_forward_rejects_broken_unicode(client: TestClient) -> None:
    headers = {"Content-Type": "application/json"}
    response = client.post("/forward", content=rb'{"text": "\ud800"}', headers=headers)
    assert response.status_code == 422


def test_russian_text_gets_a_warning(client: TestClient) -> None:
    body = client.post("/forward", json={"text": "Найдите площадь треугольника"}).json()
    assert "English" in body["warning"]


def test_history_filters_and_pagination(client: TestClient) -> None:
    for text in (DICE, MODULO, DICE):
        client.post("/forward", json={"text": text})

    page = client.get("/history", params={"limit": 1, "offset": 1}).json()
    assert page["total"] == 3
    assert [i["text"] for i in page["items"]] == [MODULO]

    theory = client.get("/history", params={"topic": "Number Theory"}).json()
    assert [i["text"] for i in theory["items"]] == [MODULO]

    today = utc_now().date().isoformat()
    assert (
        client.get("/history", params={"date_from": today, "date_to": today}).json()["total"] == 3
    )
    assert client.get("/history", params={"date_to": "9999-12-31"}).json()["total"] == 3
    assert client.get("/history", params={"date_to": "2020-01-01"}).json()["total"] == 0


def test_history_bad_requests(client: TestClient) -> None:
    assert client.get("/history", params={"topic": "Biology"}).status_code == 400
    dates = {"date_from": "2026-02-01", "date_to": "2026-01-01"}
    assert client.get("/history", params=dates).status_code == 400
    assert client.get("/history", params={"limit": 0}).status_code == 422


def test_stats(client: TestClient) -> None:
    empty = client.get("/stats").json()
    assert empty["total_requests"] == 0
    assert empty["latency_ms"] is None

    client.post("/forward", json={"text": DICE})
    client.post("/forward", json={"text": MODULO})
    client.post("/forward", json={})
    stats = client.get("/stats").json()
    assert stats["total_requests"] == 3
    assert stats["successful_requests"] == 2
    assert stats["failed_requests"] == 1
    latency = stats["latency_ms"]
    assert 0 < latency["p50"] <= latency["p90"] <= latency["p95"] <= latency["p99"]
    assert {t["topic"] for t in stats["topics"]} == {"Counting & Probability", "Number Theory"}


def test_models(client: TestClient) -> None:
    models = client.get("/models").json()
    assert [m["active"] for m in models] == [True]
