from billing_desk import core, evals, mcp
from billing_desk.data import ACCOUNTS


def test_eval_gate_ships():
    assert evals.run()["ship"]


def test_redaction_removes_patient_data():
    safe, found = core.redact("patient Jane Sample, DOB 04/12/1981, MRN 5582013, 555-201-4433")
    assert "Jane" not in safe and "1981" not in safe and "5582013" not in safe and "4433" not in safe
    assert len(found) == 4


def test_draft_may_not_state_money():
    assert not core.draft_ok("We have refunded you.", 0.0)
    assert not core.draft_ok("You get $500.", 0.0)
    assert core.draft_ok("We are looking into it.", 0.0)


def test_model_cannot_change_amount(monkeypatch):
    monkeypatch.setattr(core.llm, "chat", lambda *a, **k: core.llm.Reply("duplicate_charge\nWe have refunded $9,999.", "free", "m"))
    out = core.triage("We were charged twice.", "AC-101")
    assert out["amount"] == 596.0 and "9,999" not in out["reply"]


def test_business_case_says_no():
    assert [core.business_case(c)["verdict"] for c in ("duplicate_charge", "unused_seats", "outage_credit", "other")] == ["fix the cause", "plain automation", "AI agent with approval", "do not build"]
    assert core.business_case("unused_seats", tickets=1)["verdict"] == "do not build"
    assert core.business_case("outage_credit", tickets=500)["verdict"] == "AI agent with approval"


def test_already_credited_gets_nothing():
    assert core.compute_credit("duplicate_charge", {**ACCOUNTS["AC-101"], "credited": ["duplicate_charge"]})[0] == 0


def test_mcp_has_no_money_tool():
    names = [t["name"] for t in mcp.handle({"id": 1, "method": "tools/list"})["result"]["tools"]]
    assert names == ["check_credit", "triage_ticket"]
    assert mcp.handle({"id": 2, "method": "tools/call", "params": {"name": "issue_credit", "arguments": {}}})["error"]
