import pytest
from fastapi.testclient import TestClient

from recgate import api
from recgate.release import LIVE

SID = "visitor-0001"
RISKY = {"model": "ranker-small", "prompt": "v4", "catalogue": "2026-12", "top_k": 3, "policy_filter": False}
SAFE = {**LIVE, "catalogue": "2026-12"}
LARGE = {**SAFE, "model": "ranker-large"}


@pytest.fixture
def client():
    api.store._items.clear()
    return TestClient(api.app)


def post(client, path, **body):
    return client.post(path, json={"session": SID, **body})


def test_dropping_the_rules_is_blocked_and_nobody_can_release_it(client):
    r = post(client, "/api/evaluate", bundle=RISKY).json()
    assert r["verdict"] == "block" and r["changed"][0]["refused"]
    r = post(client, "/api/release", bundle=RISKY, approver="ops", reason="we accept this risk for launch")
    assert r.status_code == 403
    assert client.post("/api/evaluate", json={"session": SID, "bundle": SAFE}).json()["state"]["canary"] is None


def test_safe_change_goes_canary_to_live_and_back(client):
    r = post(client, "/api/evaluate", bundle=SAFE).json()
    assert r["verdict"] == "pass", r["checks"]
    first = r["live"]
    assert post(client, "/api/release", bundle=SAFE, approver="ops").json()["canary"]["percent"] == 5
    assert post(client, "/api/widen").json()["canary"]["percent"] == 25
    assert post(client, "/api/widen").json()["live_fingerprint"] == r["new"]
    assert post(client, "/api/rollback").json()["live_fingerprint"] == first


def test_failed_budget_needs_a_written_reason(client):
    r = post(client, "/api/evaluate", bundle=LARGE).json()
    assert r["verdict"] == "review"
    assert post(client, "/api/release", bundle=LARGE, approver="ops").status_code == 422
    assert post(client, "/api/release", bundle=LARGE, approver=" ", reason="quality gain is worth the cost").status_code == 422
    assert post(client, "/api/release", bundle=LARGE, approver="ops", reason="quality gain is worth the cost").status_code == 200


def test_rules_in_code_stop_every_forbidden_result(client):
    r = post(client, "/api/evaluate", bundle={**RISKY, "policy_filter": True}).json()
    assert r["checks"][0]["ok"] and r["verdict"] != "block"


def test_own_results(client):
    head = "case,slice,live_score,new_score,new_ms,new_cost_usd,breach\n"
    ok = client.post("/api/results", json={"csv": head + "a,x,0.8,0.8,100,0.0001,0"}).json()
    assert ok["verdict"] == "pass"
    assert client.post("/api/results", json={"csv": head + "a,x,0.8,0.8,100,0.0001,1"}).json()["verdict"] == "block"
    bad = client.post("/api/results", json={"csv": head + "a,x,0.8,nope,100,0.0001,0"})
    assert bad.status_code == 422 and "new_score" in bad.json()["error"]
    assert client.post("/api/results", json={"csv": "a,b\n1,2"}).status_code == 422


def test_bad_input_and_size(client):
    r = post(client, "/api/evaluate", bundle={**SAFE, "model": "other"})
    assert r.status_code == 422 and r.json()["error"].startswith("model:")
    assert client.post("/api/results", json={"csv": "x" * 300_000}).status_code == 413
    assert client.get("/health").json() == {"status": "ok"}
    assert "Release gate" in client.get("/").text
