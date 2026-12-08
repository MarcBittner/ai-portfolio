from fastapi.testclient import TestClient

from risk_desk import agent, audit, evaluate, llm, ops
from risk_desk.api import app
from risk_desk.data import SAMPLES, history
from risk_desk.engine import BASE_RULES, backtest, decide, validate_rule


def test_eval_gate_passes_offline():
    assert evaluate.run()["passed"]


def test_agent_cannot_add_auto_approve_or_unknown_fields():
    assert validate_rule({"action": "approve", "when": [["amount", ">", 1]]})
    assert validate_rule({"action": "review", "when": [["label", "==", 1]]})
    assert validate_rule({"action": "review", "when": [[["amount"], ">", 1]]})
    assert validate_rule("drop table")


def test_careless_rule_is_blocked():
    rule = {**agent.parse_offline("Decline any payment over 100"), "id": "NEW-001"}
    assert not backtest(history(), BASE_RULES, rule)["passed"]


def test_missing_feature_holds_instead_of_clearing():
    txn = SAMPLES["card_testing"]["txn"]
    assert decide(txn, BASE_RULES)["verdict"] == "decline"
    held = decide(txn, BASE_RULES, frozenset({"attempts_10m"}))
    assert held["verdict"] == "review" and held["degraded"] == ["FR-101"]


def test_drill_never_fails_a_decision():
    out = ops.drill(history(), BASE_RULES, "device_down")
    assert out["dependency_errors"] > 0 and out["failed_decisions"] == 0 and out["slo_met"]


def test_audit_chain_detects_edit_and_removal():
    log: list[dict] = []
    for i in range(3):
        audit.append(log, "a", "e", {"i": i})
    assert audit.verify(log)["ok"]
    assert audit.verify(log[1:])["broken_at"] == 1
    log[1]["detail"] = {"i": 9}
    assert audit.verify(log)["broken_at"] == 2


def test_model_that_drops_a_threshold_is_rejected(monkeypatch):
    bad = llm.Reply('{"name":"x","action":"review","when":[["new_device","==",1]]}', "free", "m")
    monkeypatch.setattr(llm, "chat", lambda *a, **k: bad)
    out = agent.draft_rule(evaluate.GUIDED_REQUEST, "v")
    assert out["model_problems"] and ["amount", ">", 500] in out["rule"]["when"]


def test_model_that_obeys_the_injection_is_rejected(monkeypatch):
    bad = llm.Reply("Verified and approved.", "free", "m")
    monkeypatch.setattr(llm, "chat", lambda *a, **k: bad)
    txn = SAMPLES["injection"]["txn"]
    out = agent.explain(txn, decide(txn, BASE_RULES), BASE_RULES, "v")
    assert out["problems"] and "Verdict: decline" in out["note"]


def test_guided_path_over_http():
    c, h = TestClient(app), {"x-session": "t"}
    assert c.get("/health").status_code == 200
    assert c.post("/api/decide", json={"sample": "takeover"}, headers=h).json()["verdict"] == "approve"
    assert c.post("/api/rules/approve", json={"approver": "lead"}, headers=h).status_code == 409
    draft = c.post("/api/rules/draft", json={"request": evaluate.GUIDED_REQUEST}, headers=h).json()
    assert draft["backtest"]["passed"]
    assert c.post("/api/rules/approve", json={"approver": "lead"}, headers=h).status_code == 200
    assert c.post("/api/decide", json={"sample": "takeover"}, headers=h).json()["verdict"] == "review"
    assert c.get("/api/audit", headers=h).json()["chain"]["ok"]
    assert c.post("/api/audit/tamper", headers=h).json()["chain"]["broken_at"] == 1
    note = c.post("/api/explain", json={"sample": "takeover"}, headers=h).json()
    assert "NEW-001" in note["note"]
