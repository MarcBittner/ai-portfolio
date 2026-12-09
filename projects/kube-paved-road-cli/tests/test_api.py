from fastapi.testclient import TestClient

from kpr import gateway
from kpr.api import app
from kpr.samples import SAMPLES

c = TestClient(app)


def build(fix):
    return c.post("/api/plan", json={"text": SAMPLES[0]["text"], "fix": fix}).json()


def act(pid, action, approver="sam"):
    return c.post("/api/act", json={"plan_id": pid, "action": action, "approver": approver}).json()["status"]


def test_gate_order():
    blocked, ok = build(False), build(True)
    assert act(blocked["plan_id"], "approve") == "refused"
    assert act(ok["plan_id"], "open_change") == "refused"
    assert act(ok["plan_id"], "approve", "") == "refused"
    assert act(ok["plan_id"], "approve") == "approved"
    assert act(ok["plan_id"], "open_change").startswith("opened")
    log = c.get("/api/audit").json()
    assert all(b["prev"] == a["hash"] for a, b in zip(log, log[1:], strict=False))


def test_invented_model_figure_is_rejected(monkeypatch):
    monkeypatch.setattr(gateway, "chat", lambda *a, **k: ("This saves $99,999 a month.", "fallback", "small model"))
    r = c.post(f"/api/memo/{build(True)['plan_id']}", json={}).json()
    assert r["source"] == "template" and r["model"]["verify"]["unsupported"] == ["$99,999"]


def test_pages():
    assert c.get("/health").json() == {"ok": True}
    assert "paved road" in c.get("/").text
    assert c.get("/api/eval").json()["passed"]
    assert c.post("/api/memo-check", json={"plan_id": "nope", "text": "x"}).status_code == 404
