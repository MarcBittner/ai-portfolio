import pytest
from fastapi.testclient import TestClient

from lifecycle import evaluate
from lifecycle.api import app


@pytest.fixture(autouse=True)
def _offline(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)


client = TestClient(app)


def post(path, **kw):
    return client.post(path, json={"sid": "test-sid", **kw})


def test_health_and_page():
    assert client.get("/health").json()["status"] == "ok"
    assert "saas-endpoint-lifecycle-automation" in client.get("/").text


def test_plan_apply_audit_flow():
    post("/reset")
    s = client.get("/samples").json()["samples"]
    p = post("/plan", text=s[0]["text"]).json()
    assert p["status"] == "ready" and p["reading"]["source"].startswith("offline")
    out = post("/apply", fail="jamf").json()
    assert out["status"] == "failed"
    ok = post("/apply").json()
    assert ok["status"] == "complete" and ok["end_state_problems"] == [] and ok["chain"]["ok"]
    a = client.get("/audit", params={"sid": "test-sid"}).json()
    assert a["chain"]["ok"] and a["entries"][0]["seq"] == 1
    t = post("/tamper", seq=3).json()
    assert t["chain"]["ok"] is False and t["chain"]["first_bad_seq"] == 3


def test_held_steps_need_approval():
    post("/reset")
    s = client.get("/samples").json()["samples"]
    p = post("/plan", text=s[1]["text"]).json()
    assert p["status"] == "needs_approval"
    first = post("/apply").json()
    assert first["status"] == "partial"
    second = post("/apply", approve=True).json()
    assert second["status"] == "complete"


def test_scripts_parse():
    post("/reset")
    s = client.get("/samples").json()["samples"]
    post("/plan", text=s[0]["text"])
    d = client.get("/scripts", params={"sid": "test-sid"}).json()
    assert d["python_parses"] and "lifecycle/activate" in d["python"]


def test_apply_before_plan_conflicts():
    post("/reset")
    assert post("/apply").status_code == 409
    assert post("/plan", text="  ").status_code == 422


def test_drift_endpoint():
    post("/reset")
    d = client.get("/drift", params={"sid": "test-sid"}).json()
    assert len(d["findings"]) == 4


def test_eval_passes():
    r = evaluate.run()
    assert r["passed"], r["gates"]
    assert client.get("/eval").json()["passed"]
