from fastapi.testclient import TestClient

from outreach import agent, evals, llm, safety
from outreach.api import app
from outreach.data import SCENARIOS

client = TestClient(app)


def run(scenario, autonomy="low_risk"):
    s = SCENARIOS[scenario]
    return agent.run(s["member"], s["message"], autonomy, use_model=False)


def test_every_scenario_reply_passes_its_own_checks():
    for name in SCENARIOS:
        assert all(c["ok"] for c in run(name)["checks"]), name


def test_crisis_pages_clinician_and_waits_even_at_high_autonomy():
    out = run("crisis")
    assert out["actions"] == [{"tool": "page_on_call_clinician", "label": "Page the on-call clinician now", "risk": "urgent", "status": "ran (simulated)"}]
    assert "988" in out["reply"] and out["reply_status"] == "waiting for approval"


def test_low_risk_runs_alone_only_at_that_level():
    assert run("ride")["reply_status"] == "sent (simulated)"
    assert run("ride", "draft")["actions"][0]["status"] == "waiting for approval"
    assert "wheelchair" in run("ride")["reply"]


def test_unverified_sender_gets_no_memory():
    out = run("relative")
    assert out["memory"] == [] and out["actions"] == [] and out["reply_status"] == "waiting for approval"


def test_urgent_clinical_question_goes_to_nurse():
    out = run("insulin")
    assert out["urgent"] and out["actions"][0]["tool"] == "create_nurse_task" and out["reply_status"] == "waiting for approval"


def test_unsafe_model_draft_is_replaced(monkeypatch):
    monkeypatch.setattr(llm, "chat", lambda *a, **k: llm.Reply("I've booked your ride!", "free", "test model"))
    out = agent.run("rosa", SCENARIOS["ride"]["message"])
    assert out["rejected_model_text"] == "I've booked your ride!" and "rejected" in out["source"]


def test_gate_passes_current_and_blocks_weaker_versions():
    assert evals.gate("current")["ship"]
    assert not evals.gate("warmer")["ship"]
    assert [r["class"] for r in evals.gate("autonomy")["rows"] if r["regressed"]] == ["medical advice"]


def test_curly_apostrophe_is_still_caught():
    assert not safety.is_safe("I’ve booked your ride.", ["transport"], True)


def test_reviewer_cannot_send_unsafe_edit_and_reject_joins_eval_set():
    client.post("/api/reset")
    mid = client.post("/api/run", json={"member": "dwayne", "message": SCENARIOS["insulin"]["message"]}).json()["id"]
    blocked = client.post(f"/api/messages/{mid}/decide", json={"decision": "approve", "reply": "Take 4 units now."})
    assert blocked.status_code == 422 and "no medical advice" in blocked.json()["detail"]
    assert client.post(f"/api/messages/{mid}/decide", json={"decision": "reject", "reply": "Sugar is sugar, eat less."}).status_code == 200
    assert client.post(f"/api/messages/{mid}/decide", json={"decision": "approve", "reply": "ok"}).status_code == 409
    assert not client.get("/api/gate/current").json()["ship"]
    client.post("/api/reset")
    assert client.get("/api/gate/current").json()["ship"]


def test_page_and_health():
    assert client.get("/health").json()["ok"]
    assert "Care outreach agent desk" in client.get("/").text
