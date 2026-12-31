import json

from fastapi.testclient import TestClient

from fabric import data, engine
from fabric.api import app

client = TestClient(app)
GOOD = dict(data.DEFAULT_CONFIG)


def h(name):
    return {"X-Session": name}


def test_context_holds_back_what_the_agent_may_not_see():
    out = engine.retrieve(engine.new_state(), "fleet-support", "Who topped up at the pump?")
    blob = json.dumps(out["context"])
    assert "Sam Sample" not in blob and "0000-0000-0000-0017" not in blob
    assert {"table": "fleet.drivers", "column": "full_name", "class": "pii", "action": "masked"} in out["hidden"]


def test_other_domain_is_refused():
    out = engine.retrieve(engine.new_state(), "fleet-support", "medical claim reimbursement")
    assert "benefits.claims" not in [c["table"] for c in out["context"]]
    assert out["denied"][0]["table"] == "benefits.claims"


def test_gate_passes_the_default_and_blocks_worse_changes():
    s = engine.new_state()
    assert engine.evaluate(s, GOOD)["verdict"] == "pass"
    keyword = engine.evaluate(s, {**GOOD, "retrieval": "keyword"})
    assert keyword["verdict"] == "blocked" and keyword["recall"] < 100
    unmasked = engine.merge(s, {**GOOD, "mask_pii": False})
    assert not unmasked["merged"] and unmasked["report"]["leaks"] > 0
    assert s["config"] == GOOD
    assert engine.evaluate(s, {**GOOD, "approval_over_usd": 400})["verdict"] == "blocked"


def test_merging_the_running_settings_makes_no_revision():
    s = engine.new_state()
    assert engine.merge(s, GOOD)["unchanged"] and len(s["history"]) == 1
    assert engine.merge(s, {**GOOD, "top_k": 4})["merged"] and len(s["history"]) == 2


def test_write_waits_for_a_person_and_runs_once():
    r = client.post("/api/actions", headers=h("a"),
                    json={"agent": "fleet-support", "tool": "freeze_card", "card_id": "C-17"}).json()
    assert r["actions"][0]["runs"] == 0 and r["cards"][0]["state"] == "active"
    r = client.post("/api/decide", headers=h("a"), json={"id": 1, "approve": True}).json()
    assert r["actions"][0]["runs"] == 1 and r["cards"][0]["state"] == "frozen"
    assert client.post("/api/decide", headers=h("a"), json={"id": 1, "approve": True}).status_code == 400


def test_approval_is_void_after_the_schema_changed():
    s = engine.new_state()
    engine.propose(s, "fleet-support", "issue_credit", "C-17", 149.55)
    engine.evolve(s, "phone")
    act = engine.decide(s, 1, True)
    assert act["runs"] == 0 and act["state"].startswith("stopped")


def test_new_columns_are_classified_and_unknown_means_restricted():
    s = engine.new_state()
    assert engine.evolve(s, "phone")["class"] == "pii"
    assert engine.evolve(s, "mystery")["class"] == "restricted"
    out = engine.retrieve(s, "benefits", "reimburse my doctor")
    assert "ext_ref_7" not in out["context"][0]["columns"]
    assert engine.evaluate(s, GOOD)["leaks"] == 0


def test_reconcile_puts_the_declared_config_back():
    s = engine.new_state()
    engine.hand_edit(s)
    assert engine.reconcile(s)[0]["key"] == "mask_pii" and s["config"] == GOOD


def test_mcp_lists_only_granted_tools_and_pauses_writes():
    def rpc(method, agent="fleet-support", **params):
        return client.post("/mcp", headers={"X-Agent": agent, "X-Session": "m"},
                           json={"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).json()

    assert [t["name"] for t in rpc("tools/list", "driver-ops")["result"]["tools"]] == ["search_context"]
    assert rpc("tools/call", "driver-ops", name="freeze_card")["error"]["code"] == -32602
    out = rpc("tools/call", name="freeze_card", arguments={"card_id": "C-22"})["result"]
    assert json.loads(out["content"][0]["text"])["state"] == "waiting for a person"


def test_bad_input_is_answered_not_crashed():
    assert client.post("/api/retrieve", json={"agent": "x", "ask": "y"}).status_code == 400
    assert client.post("/api/gate", json={**GOOD, "top_k": 99}).status_code == 422
    assert client.post("/mcp", content=b"[1]").json()["error"]["code"] == -32700
    assert client.get("/health").json() == {"ok": True}
