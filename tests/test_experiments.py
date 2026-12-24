from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient


def test_list_experiments(client: TestClient) -> None:
    body = client.get("/experiments", params={"limit": 5}).json()
    assert body["total"] == 12
    assert len(body["items"]) == 5

    fasttext = client.get("/experiments", params={"model_type": "fasttext"}).json()
    assert {e["model_type"] for e in fasttext["items"]} == {"fasttext"}


def test_experiment_metrics(client: TestClient) -> None:
    experiments = client.get("/experiments").json()["items"]
    fasttext = next(e for e in experiments if e["name"] == "fasttext")
    metrics = client.get(f"/experiments/{fasttext['id']}/metrics").json()["metrics"]
    assert {"split": "test", "name": "macro_f1", "value": 0.802, "std": 0.011} in metrics
    assert client.get("/experiments/999999/metrics").status_code == 404


def test_compare_models(client: TestClient) -> None:
    rows = client.get("/models/compare").json()["items"]
    assert rows[0]["experiment_name"] == "logreg-improved"
    values = [r["value"] for r in rows]
    assert values == sorted(values, reverse=True)
    assert client.get("/models/compare", params={"split": "val"}).json()["items"]
    empty = client.get("/models/compare", params={"split": "val", "metric": "accuracy"})
    assert empty.status_code == 404
    assert client.get("/models/compare", params={"metric": "speed"}).status_code == 422


def test_migrations_match_models(client: TestClient, alembic_config: Config) -> None:
    command.check(alembic_config)  # raises if a table changed without a migration
