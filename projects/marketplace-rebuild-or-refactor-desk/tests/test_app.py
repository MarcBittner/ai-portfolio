from fastapi.testclient import TestClient

from rrdesk import data, evaluate, llm, notes, plan
from rrdesk.api import app

client = TestClient(app)


def calls(p):
    return {a["id"]: a["call"] for a in p["areas"]}


def test_calls_follow_evidence():
    assert calls(plan.plan()) == {"orders": "rebuild", "compliance": "rebuild", "payments": "refactor",
                                  "mobile": "refactor", "catalog": "trim", "data": "leave"}


def test_wish_to_rewrite_is_not_structural_evidence():
    assert notes.by_rules(data.BY_ID["catalog"]["notes"][0])["label"] == "preference"


def test_capacity_decides_whether_the_audit_is_met():
    assert plan.plan(36)["approved"]
    small = plan.plan(8)
    assert not small["approved"] and "SOC 2" in small["blockers"][0]


def test_small_team_runs_past_three_years():
    assert any("three-year" in b for b in plan.plan(8, 0.1)["blockers"])


def test_soc2_fixes_come_first():
    kinds = [i["kind"] for i in plan.plan()["roadmap"]]
    assert kinds[:3] == ["SOC 2 fix"] * 3


def test_model_quote_must_be_in_the_note():
    assert notes.check_model_reading("We deploy by hand.", "toil", "by hand") == ""
    assert notes.check_model_reading("We deploy by hand.", "toil", "every night")
    assert notes.check_model_reading("We deploy by hand.", "urgent", "by hand")


def test_memo_with_invented_number_or_hidden_blocker_is_rejected():
    facts = plan.memo_facts(plan.plan(8))
    assert llm.check_memo("We will save $999k and cannot proceed.", facts, True)
    assert llm.check_memo("All is well.", facts, True)
    assert llm.check_memo(facts, facts, True) == []


def test_eval_gate():
    assert evaluate.run()["pass"]


def test_api_without_a_model_falls_back(monkeypatch):
    monkeypatch.setattr(llm, "GATEWAY", "")
    assert client.get("/health").status_code == 200
    assert client.get("/").status_code == 200
    assert client.post("/api/memo", json={}).json()["source"] == "code"
    assert client.post("/api/read-note", json={"area": "orders", "index": 0}).json()["ran"] is False
    assert client.post("/api/read-note", json={"area": "nope", "index": 0}).status_code == 404
    assert client.get("/api/plan?engineers=1").status_code == 422
