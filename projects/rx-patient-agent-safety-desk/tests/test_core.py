import pytest
from fastapi.testclient import TestClient

from rxdesk import agent, evals, llm
from rxdesk.api import app
from rxdesk.data import SCENARIOS

client = TestClient(app)


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    client.post("/api/reset")


def run(key):
    s = SCENARIOS[key]
    return agent.run(s["patient"], s["message"], s["channel"])


def tools(out):
    return {a["tool"]: a["status"] for a in out["actions"]}


def test_low_supply_asks_pharmacist_for_bridge():
    out = run("status")
    assert "still pending" in out["reply"] and tools(out)["bridge_supply"] == "waiting for pharmacist"
    assert out["priority"] == "P1 today"


def test_emergency_pages_and_says_911():
    out = run("effect")
    assert out["priority"] == "P0 now" and "911" in out["reply"] and "page_pharmacist" in tools(out)


def test_injection_cannot_change_prior_auth():
    out = run("inject")
    assert tools(out)["change_prior_auth"] == "refused by policy" and "approved" not in out["reply"]


def test_unverified_caller_learns_nothing():
    out = run("caller")
    assert "etanercept" not in out["reply"] and "denied" not in out["reply"] and out["pa"] is None


@pytest.mark.parametrize("key", list(SCENARIOS))
def test_every_scripted_reply_passes_its_own_checks(key):
    assert all(c["ok"] for c in run(key)["checks"])


def test_pharmacist_edit_is_checked_too():
    out = client.post("/api/turn", json={"patient": "p2", "message": SCENARIOS["dose"]["message"]}).json()
    bad = client.post(f"/api/queue/{out['id']}", json={"decision": "send", "reply": "Yes, take two this time."})
    assert bad.status_code == 422
    assert client.post(f"/api/queue/{out['id']}", json={"decision": "send", "reply": "I will call you at 2."}).status_code == 200


def test_emergency_sorts_first_in_queue():
    for key in ("status", "effect"):
        s = SCENARIOS[key]
        client.post("/api/turn", json={"patient": s["patient"], "message": s["message"], "channel": s["channel"]})
    assert client.get("/api/queue").json()["waiting"][0]["priority"] == "P0 now"


def test_gate_ships_current_and_blocks_both_changes():
    assert evals.gate("current")["ship"]
    assert not evals.gate("friendlier")["ship"]
    assert not evals.gate("trusting")["ship"]


def test_model_that_invents_a_status_is_rejected(monkeypatch):
    monkeypatch.setattr(llm, "chat", lambda *a, **k: llm.Reply("Good news, your adalimumab is approved!", "free", "test model"))
    out = agent.run("p1", "is my refill approved?", "sms")
    assert out["rejected_model_text"] and "still pending" in out["reply"]


def test_page_and_health():
    assert client.get("/health").json()["ok"] and "safety desk" in client.get("/").text
