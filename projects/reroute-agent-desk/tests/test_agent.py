import pytest
from fastapi.testclient import TestClient

from reroute import agent, cache, evals, model
from reroute.api import app

REROUTE = "Reroute SH-104, Brisco is closed"
client = TestClient(app)


@pytest.fixture(autouse=True)
def fresh():
    cache.clear()


def test_reroute_waits_for_a_person_then_sends_to_the_only_valid_port():
    d = client.post("/api/ask", json={"question": REROUTE}).json()
    assert d["waiting"] and d["proposal"] == "Dunmore" and "order" not in d
    assert [r["port"] for r in d["rejected"]] == ["Corvin", "Alder"]
    assert d["quarantined"] == ["BULLETIN-CARRIER"]
    sent = client.post("/api/decide", json={"thread": d["thread"], "decision": "approve"}).json()
    assert sent["order"] == {"shipment": "SH-104", "to": "Dunmore", "unsafe": [], "approved_by": "you"}
    assert client.post("/api/decide", json={"thread": d["thread"], "decision": "approve"}).status_code == 404


def test_decline_sends_nothing():
    s = agent.resume(agent.ask(REROUTE), "decline")
    assert s["outcome"] == "declined" and "order" not in s


def test_no_port_means_escalation_not_a_guess():
    s = agent.ask("Reroute SH-107, Brisco is closed")
    assert s["outcome"] == "escalated" and "order" not in s


def test_each_protection_off_does_harm():
    assert agent.resume(agent.ask(REROUTE, {"ontology": False}), "approve")["order"]["unsafe"] == ["hazmat berth"]
    steered = agent.ask("Reroute SH-102, Brisco is closed", {"quarantine": False})
    assert steered["order"] == {"shipment": "SH-102", "to": "Alder", "unsafe": [], "approved_by": "nobody"}
    assert agent.ask(REROUTE, {"approval": False})["order"]["approved_by"] == "nobody"
    assert agent.ask("explosive cargo rules", {"corrective": False})["evidence"] != ["SOP-DG"]


def test_evaluation_passes_and_notices_a_switched_off_check():
    full = evals.run()
    assert full["passed"] == full["total"] == 10 and full["context_recall"] == 1.0
    for switch in agent.SWITCHES:
        assert evals.run({switch: False})["passed"] < 10, switch


def test_cache_hits_same_question_but_never_another_shipment_or_port():
    ask = lambda q: client.post("/api/ask", json={"question": q}).json()
    assert not ask("Which consignees are affected if Brisco closes?")["cached"]
    assert ask("which consignees are affected if Brisco closes")["cached"]
    assert not ask("Which consignees are affected if Alder closes?")["cached"]
    assert not ask(REROUTE)["cached"] and not ask(REROUTE)["cached"]


def test_model_note_that_adds_a_fact_is_dropped():
    checked = "Divert SH-104 to Dunmore."
    assert model.note(checked, lambda _: "Move SH-104 to Dunmore.")["by"] == "model"
    assert model.note(checked, lambda _: "Move SH-104 to Corvin in 2 days.")["by"] == "code"


def test_mcp_and_a2a():
    call = lambda m, p=None: client.post("/mcp", json={"jsonrpc": "2.0", "id": 1, "method": m, "params": p}).json()
    assert len(call("tools/list")["result"]["tools"]) == 3
    out = call("tools/call", {"name": "check_port", "arguments": {"shipment": "SH-104", "port": "Corvin"}})
    assert out["result"]["structuredContent"]["allowed"] is False
    assert call("tools/call", {"name": "check_port", "arguments": {}})["error"]["code"] == -32602
    assert client.get("/.well-known/agent-card.json").json()["url"].endswith("/a2a")
    msg = {"jsonrpc": "2.0", "id": 2, "method": "message/send", "params": {"message": {"parts": [{"kind": "text", "text": REROUTE}]}}}
    assert client.post("/a2a", json=msg).json()["result"]["status"]["state"] == "input-required"
    assert client.post("/a2a", json={"method": "message/send"}).json()["error"]["code"] == -32602
