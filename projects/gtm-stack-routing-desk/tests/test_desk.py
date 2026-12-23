from fastapi.testclient import TestClient

from gtmdesk import ai, routing, stack
from gtmdesk.api import app

FIXED = routing.Rules(tier1_to_owner=True, partner_to_manager=True, skip_away_reps=True, escalate_missed=True)


def test_audit_reasons_and_savings():
    out = stack.audit()
    verdicts = {r["name"]: r["verdict"] for r in out["tools"]}
    assert verdicts["CRM (Salesforce)"] == "Keep"
    assert verdicts["Partner-team sequencer"] == "Consolidate"
    assert verdicts["Attribution dashboard"] == "Cut"
    assert verdicts["Event badge scanner"] == "Fix integration"
    kept = stack.audit({"Attribution dashboard": "Keep"})
    assert out["totals"]["annual_savings"] - kept["totals"]["annual_savings"] == 22000


def test_unknown_override_is_ignored():
    assert stack.audit({"Call recorder": "Explode"}) == stack.audit()


def test_fixing_the_rules_improves_the_funnel():
    before, after = routing.run(routing.Rules())["summary"], routing.run(FIXED)["summary"]
    assert before["unassigned"] > 0 and after["unassigned"] == 0
    assert after["within_sla_pct"] > before["within_sla_pct"]
    assert after["pipeline"] > before["pipeline"]


def test_higher_score_bar_means_fewer_mql():
    assert routing.run(routing.Rules(mql_score=80))["summary"]["mql"] < routing.run(routing.Rules())["summary"]["mql"]


def test_sop_follows_the_rules():
    assert "partner manager" not in routing.sop(routing.Rules())
    assert "partner manager" in routing.sop(FIXED)
    assert "| 1 | 1 |" in routing.sop(FIXED)


def test_answer_with_an_invented_number_is_rejected():
    audit, run = stack.audit(), routing.run(routing.Rules())
    bad = ai.answer("How much can we save?", audit, run, chat=lambda *_: ("You save $1,234,567.", "m"))
    assert bad["source"].startswith("Written by code")
    total = f"${audit['totals']['annual_savings']:,}"
    good = ai.answer("How much can we save?", audit, run, chat=lambda *_: (f"You save {total}.", "m"))
    assert good["source"] == "m"


def test_answer_that_drops_a_kept_tool_is_rejected():
    audit, run = stack.audit(), routing.run(routing.Rules())
    out = ai.answer("What should we cut?", audit, run, chat=lambda *_: ("Cut Contact enrichment.", "m"))
    assert out["source"].startswith("Written by code")


def test_answer_naming_an_owned_tool_as_unowned_is_rejected():
    audit, run = stack.audit(), routing.run(routing.Rules())
    out = ai.answer("Which tools have no owner?", audit, run, chat=lambda *_: ("Contact enrichment.", "m"))
    assert "Attribution dashboard" in out["text"]


def test_lead_question_explains_the_misses():
    audit, run = stack.audit(), routing.run(routing.Rules())
    text = ai.plain_answer("Why are leads missing their SLA?", audit, run)
    assert "No rule covers partner referrals" in text


def test_api(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    c = TestClient(app)
    assert c.get("/health").status_code == 200
    assert c.post("/api/routing", json={}).json()["sop"].startswith("# Inbound lead")
    assert c.post("/api/skill", json={}).text.startswith("---\nname: lead-handling")
    assert "a year" in c.post("/api/ask", json={"question": "What should we cut?"}).json()["text"]
    assert c.post("/api/routing", json={"mql_score": 500}).status_code == 422
