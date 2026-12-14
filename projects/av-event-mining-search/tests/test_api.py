import pytest
from fastapi.testclient import TestClient

from avmine.api import app

client = TestClient(app)


def test_health_and_page():
    d = client.get("/health").json()
    assert d["status"] == "ok" and d["clips"] == 1500
    assert "av-event-mining-search" in client.get("/").text


def test_search_and_compare():
    r = client.post("/search", json={"q": "cyclist cut-in after dark", "mode": "vector", "k": 5}).json()
    assert len(r["results"]) == 5
    c = client.post("/compare", json={"q": "deer on a country road"}).json()
    assert set(c["modes"]) == {"bm25", "vector", "hybrid"}


@pytest.mark.parametrize("body", [{"q": "x"}, {"q": "deer", "mode": "nope"}, {"q": "deer", "weather": "hail"}])
def test_bad_input_is_422(body):
    assert client.post("/search", json=body).status_code == 422


def test_curate_manifest_is_stable_and_stamped():
    body = {"q": "deer on a country road after dark", "k": 10}
    a = client.post("/curate", json=body).json()
    b = client.post("/curate", json=body).json()
    assert a == b and a["dataset_id"].startswith("ds-") and a["size"] == 10
    assert a["lineage"]["index_version"] == client.get("/health").json()["index"]
    c = client.post("/curate", json={**body, "k": 11}).json()
    assert c["sha256"] != a["sha256"]


def test_eval_endpoint():
    assert client.get("/eval").json()["passed"] is True
