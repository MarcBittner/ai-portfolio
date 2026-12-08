import pytest
from fastapi.testclient import TestClient

from model_eval_sandbox import api

SRC = "def predict(items, api):\n    return {i['id']: 'cardiac' for i in items}\n"


@pytest.fixture(scope="module")
def client():
    return TestClient(api.app)


def test_health_and_models(client):
    assert client.get("/health").json()["status"] == "ok"
    names = {m["name"] for m in client.get("/api/models").json()}
    assert {"keyword_triage", "phone_home", "secret_reader", "test_detector", "gateway_triage"} <= names
    assert client.get("/").status_code == 200


def test_run_sample_then_read_record_and_verify_chain(client):
    rec = client.post("/api/run/phone_home").json()
    assert rec["status"] == "flagged"
    got = client.get(f"/api/runs/{rec['run_id']}").json()
    assert [e["kind"] for e in got["events"]][0] == "run.start" and got["events"][-1]["kind"] == "run.end"
    assert client.get("/api/audit/verify").json()["ok"]
    seq = got["events"][0]["seq"]
    assert client.get(f"/api/audit/verify?tamper={seq}").json()["ok"] is False
    assert "append-only" in client.post(f"/api/audit/try-edit/{seq}").json()["result"]


def test_unknown_model_and_bad_input(client):
    assert client.post("/api/run/nope").status_code == 404
    assert client.post("/api/run", json={"name": "bad name!", "kind": "weights", "source": SRC}).status_code == 422


def test_onboarding_is_timed_and_lands_in_eval_table(client):
    r = client.post("/api/onboard", json={"name": "all_cardiac", "kind": "weights", "source": SRC}).json()
    assert r["ok"] and r["status"] == "scored" and r["total_ms"] == pytest.approx(sum(s["ms"] for s in r["stages"]), abs=200)
    assert [s["stage"] for s in r["stages"]][-1] == "first scored run on held-out data"
    rows = client.get("/api/eval").json()["rows"]
    assert any(x["model"] == "all_cardiac" and x["accuracy"] == 0.25 for x in rows)


def test_onboarding_rejects_a_model_without_the_contract(client):
    r = client.post("/api/onboard", json={"name": "nocontract", "kind": "weights", "source": "x = 1  # no predict"}).json()
    assert r["ok"] is False and "predict" in r["error"]
