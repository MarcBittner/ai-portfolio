from fastapi.testclient import TestClient

from reconciler.api import app

c = TestClient(app)
H = {"x-session": "t1"}


def test_health():
    assert c.get("/health").json()["status"] == "ok"


def test_guided_path():
    c.post("/api/reset", headers=H)
    r = c.post("/api/draft", json={"text": "Serve llama 70b for the search team, 8k context, 20 concurrent users, 2 replicas."}, headers=H).json()
    assert r["plan"]["ok"]
    assert c.post("/api/apply", json={"spec": r["draft"]["spec"], "approver": ""}, headers=H).status_code == 409
    v = c.post("/api/apply", json={"spec": r["draft"]["spec"], "approver": "ana"}, headers=H).json()["view"]
    assert v["quota"]["search"]["used"] > 2
    s = c.post("/api/scenario/kv_oom", headers=H).json()
    assert s["diagnosis"]["cause"] == "kv_oom"
    assert c.post("/api/fix", json={"option": 0, "approver": ""}, headers=H).status_code == 409
    f = c.post("/api/fix", json={"option": 0, "approver": "ana"}, headers=H).json()
    assert f["plan"]["ok"]
    assert any("applied fix" in a["what"] for a in c.get("/api/audit", headers=H).json())


def test_sessions_are_isolated():
    c.post("/api/scenario/node_loss", headers={"x-session": "a"})
    assert all(n["healthy"] for n in c.get("/api/cluster", headers={"x-session": "b"}).json()["nodes"])


def test_unknown_scenario_and_eval():
    assert c.post("/api/scenario/nope", headers=H).status_code == 404
    assert c.get("/api/eval").json()["passed"]
