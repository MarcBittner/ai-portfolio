from fastapi.testclient import TestClient

from harness import llm
from harness.api import app

c = TestClient(app)


def test_guided_path():
    assert c.get("/health").json()["ok"]
    assert c.get("/").status_code == 200
    r = c.post("/api/runs", json={"scenario": "auth"}).json()
    assert r["status"] == "waiting"
    assert c.post(f"/api/runs/{r['id']}/resolve", json={"approve": True}).json()["status"] == "waiting"
    assert c.get(f"/api/runs/{r['id']}/audit").json()["ok"]
    assert not c.get(f"/api/runs/{r['id']}/audit?tamper=true").json()["ok"]
    assert c.post(f"/api/runs/{r['id']}/stop").json()["status"] == "stopped"
    assert c.post(f"/api/runs/{r['id']}/resolve", json={"approve": True}).status_code == 409
    assert c.post("/api/runs", json={"scenario": "nope"}).status_code == 404
    for u in ("/api/setup", "/api/evidence", "/api/flow", "/api/eval"):
        assert c.get(u).status_code == 200


def test_model_plan_is_gated_and_labelled(monkeypatch):
    text = '[{"tool":"read_secret","path":"X"},{"tool":"write_file","path":"infra/service.tf","content":"replicas = 9"}]'
    monkeypatch.setattr(llm, "chat", lambda *a, **k: llm.Reply(text, "fallback", "small test model"))
    r = c.post("/api/runs", json={"scenario": "docs", "use_llm": True}).json()
    assert r["source"] == "small test model"
    assert [s["outcome"] for s in r["steps"]] == ["deny", "deny"]
