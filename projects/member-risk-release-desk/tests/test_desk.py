import pytest
from fastapi.testclient import TestClient

from riskdesk.api import app
from riskdesk.data import SPECS

client = TestClient(app)


@pytest.fixture(autouse=True)
def fresh():
    client.post("/api/reset", json={})


def train(key="readmit", **body):
    return client.post(f"/api/models/{key}/train", json=body).json()["candidate"]


def failed(candidate):
    return {g["id"] for g in candidate["gates"] if not g["pass"]}


def sign_all(key, who="Reviewer"):
    for role in ["Business owner", "Legal", "Compliance"]:
        assert client.post(f"/api/models/{key}/sign", json={"role": role, "who": who}).status_code == 200


@pytest.mark.parametrize("key", list(SPECS))
def test_serving_models_clear_their_floor(key):
    assert client.get(f"/api/models/{key}").json()["serving"]["metrics"]["auc"] >= SPECS[key].floor


def test_leaky_feature_is_caught_by_rebuilding_without_later_claims():
    assert client.get("/api/dataset?leaky=false").json()["leaking"] == []
    assert client.get("/api/dataset?leaky=true").json()["leaking"] == ["visits_around_index"]
    assert "leakage" in failed(train(leaky=True))
    sign_all("readmit")
    refused = client.post("/api/models/readmit/release", json={"who": "Team manager"})
    assert refused.status_code == 409 and "scoring date" in refused.json()["detail"]


def test_release_needs_three_signoffs_from_someone_else():
    candidate = train(author="Sam")
    assert failed(candidate) == set()
    assert client.post("/api/models/readmit/release", json={"who": "Team manager"}).status_code == 409
    assert client.post("/api/models/readmit/sign", json={"role": "Legal", "who": "sam"}).status_code == 409
    sign_all("readmit")
    assert client.post("/api/models/readmit/release", json={"who": "Sam"}).status_code == 409
    released = client.post("/api/models/readmit/release", json={"who": "Team manager"}).json()
    assert released["serving"]["version"] == "1.1" and released["candidate"] is None
    assert client.post("/api/models/readmit/rollback", json={}).json()["serving"]["version"] == "1.0"


def test_monitoring_finds_the_planted_faults():
    er = client.get("/api/models/er").json()["months"]
    assert er[0]["problems"] == []
    assert any("er_visits_12m" in p for p in er[4]["problems"])
    assert any("accuracy" in p for p in er[4]["problems"])
    assert er[4]["late"]
    assert er[5]["problems"] == ["age has drifted"]


@pytest.mark.parametrize("key", list(SPECS))
def test_retraining_on_the_latest_month_clears_the_gates_and_the_drift(key):
    candidate = train(key, cohort=6)
    assert failed(candidate) == set()
    sign_all(key)
    released = client.post(f"/api/models/{key}/release", json={"who": "Team manager"}).json()
    assert released["months"][-1]["problems"] == []


def test_memo_and_log():
    assert "do not release" in (train(leaky=True) and client.get("/api/models/readmit/memo").text)
    log = client.get("/api/log").json()
    assert len({e["hash"] for e in log}) == len(log)
    assert client.get("/api/models/nope").status_code == 404
