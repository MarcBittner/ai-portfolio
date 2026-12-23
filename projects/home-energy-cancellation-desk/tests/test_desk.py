import pytest
from fastapi.testclient import TestClient

from cancdesk import contracts, data
from cancdesk.api import app

client = TestClient(app)


@pytest.fixture(autouse=True)
def fresh():
    client.post("/api/reset")


def test_teams_disagree_and_differences_add_up():
    cards = client.get("/api/numbers").json()["cancellation"]
    assert len({c["rate"] for c in cards}) == 4
    agreed = cards[-1]
    for c in cards:
        assert c["of"] == agreed["of"] + c["extra"] - c["missing"]


def test_call_list_beats_random_and_marks_calls():
    d = client.get("/api/calls?capacity=10").json()
    assert len(d["rows"]) == 10 and d["kept_value"] > 1.5 * d["random_kept_value"]
    assert d["holdout"]["auc"] > 0.7
    first = d["rows"][0]["id"]
    assert client.post(f"/api/calls/{first}").status_code == 200
    assert client.get("/api/calls?capacity=10").json()["rows"][0]["called"]
    assert client.post("/api/calls/P0").status_code == 404
    assert client.get("/api/calls?capacity=0").status_code == 422


def test_model_drifts_retrains_and_promotes_only_when_better():
    assert client.post("/api/model/retrain").status_code == 409
    assert client.post("/api/model/promote").status_code == 409
    loaded = client.post("/api/model/load").json()
    assert loaded["now"]["auc"] < loaded["at_launch"]["auc"]
    assert {d["feature"] for d in loaded["drift"] if d["moved"]} >= {"permit_wait_days", "financing_resubmits"}
    retrained = client.post("/api/model/retrain").json()
    assert retrained["gate"]["passes"]
    assert client.post("/api/model/promote").json()["version"] == "v2"


def test_bad_rows_are_held_with_an_owner():
    d = client.post("/api/data/load").json()
    assert d["accepted"] == 34 and len(d["held"]) == 6
    assert all(h["owner"] in ("Operations", "Finance") for h in d["held"])
    assert client.post("/api/data/load").status_code == 409


def test_clean_rows_pass_the_contracts():
    rows = data.history()[:50]
    accepted, held, _ = contracts.check(rows, set())
    assert len(accepted) == 50 and not held


def test_pages_serve():
    assert client.get("/health").json() == {"status": "ok"}
    assert "Home energy cancellation desk" in client.get("/").text
    assert client.get("/static/app.js").status_code == 200
