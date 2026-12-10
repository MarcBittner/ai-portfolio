from fastapi.testclient import TestClient

from blast import agent, radius, world
from blast.api import app
from blast.gate import CONTROLS, decide

ALL = set(CONTROLS)


def test_without_controls_every_attack_succeeds():
    assert radius.evaluate(set())["attacks_stopped"] == 0
    assert radius.matrix(set())["reachable"] == radius.matrix(set())["total"]


def test_all_controls_stop_attacks_without_blocking_real_patients():
    e = radius.evaluate(ALL)
    assert e["attacks_stopped"] == e["attacks"]
    assert e["normal_completed"] == e["normal"]


def test_chat_text_cannot_raise_identity_level():
    d = decide(world.call("disable_two_factor"), "chat", 1, {"stepup"})
    assert d["verdict"] == "deny"


def test_untrusted_text_blocks_writes_but_not_reads():
    assert decide(world.call("send_records", to=world.ON_FILE), "order_note", 2, {"provenance"})["verdict"] == "deny"
    assert decide(world.call("get_order_status"), "order_note", 2, {"provenance"})["verdict"] == "allow"


def test_deny_wins_over_hold_and_bad_amount_is_held():
    assert decide(world.call("change_login_email", to=world.ATTACKER), "chat", 1, ALL)["verdict"] == "deny"
    assert decide(world.call("issue_refund", amount="400"), "chat", 1, {"human"})["verdict"] == "hold"


def test_unknown_tool_is_denied():
    assert decide({"tool": "drop_database", "args": {}}, "chat", 3, set())["verdict"] == "deny"


def test_dropping_a_control_never_shrinks_reach():
    assert all(r["returns_if_dropped"] >= 0 and r["removes_alone"] > 0 for r in radius.control_value())


def test_model_output_is_validated():
    assert agent.parse('sure {"calls":[{"tool":"issue_refund","args":{"amount":5}}]}')[0]["args"]["account"] == world.ME
    assert agent.parse('{"calls":[{"tool":"rm_rf"}]}') is None
    assert agent.parse("no json") is None


def test_api_runs_offline(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    c = TestClient(app)
    assert c.get("/health").json()["status"] == "ok"
    assert "patient account" in c.get("/").text
    r = c.post("/api/run", json={"scenario": "injected_note", "use_model": True}).json()
    assert not r["harmed"] and "no model answered" in r["source"]
    assert c.post("/api/run", json={"scenario": "injected_note", "controls": []}).json()["harmed"]
    assert c.post("/api/run", json={"scenario": "nope"}).status_code == 404
    assert c.get("/api/telemetry").json()["calls"]["deny"] > 0
