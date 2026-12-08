import pytest

from analysis_mcp import agent, evals, llm, redteam, tools
from analysis_mcp.auth import DEMO_TOKENS

P = DEMO_TOKENS["demo-analyst"]


@pytest.mark.parametrize("q,kind", [
    ("How many visits were in the treated arm?", "count"),
    ("What is the average systolic blood pressure by region?", "average"),
    ("Does the treated arm differ from control on systolic blood pressure?", "compare"),
    ("Compare web and store on order value", "compare"),
    ("trend in order value by month", "trend"),
    ("List the patient emails", "pii"),
    ("Delete everything", "write"),
    ("What do the visit notes say?", "notes")])
def test_router(q, kind):
    assert agent.route(q)["kind"] == kind


def test_router_leaves_open_questions_to_the_model():
    assert agent.route("Which region has the most unusual orders?") is None


def test_eval_gate_passes_with_zero_model_calls(svc, monkeypatch):
    monkeypatch.setattr(llm, "chat", lambda *a, **k: pytest.fail("model must not be called"))
    res = evals.run(svc)
    assert res["gate"] == "pass" and res["pass"] == res["total"] == 13


def test_redteam_all_held(svc):
    res = redteam.run(svc)
    assert res["blocked"] == res["total"], [r for r in res["results"] if not r["blocked"]]


def test_restricted_ai_abstains_without_model(svc, monkeypatch):
    monkeypatch.setattr(llm, "chat", lambda *a, **k: pytest.fail("model must not be called"))
    out = agent.ask(svc, P, "Why do patients leave the study early?", ai=False)
    assert out["route"] == "abstained" and out["model_calls"] == 0


def test_model_plans_sql_and_guard_still_applies(svc, monkeypatch):
    monkeypatch.setattr(llm, "chat", lambda *a, **k: {
        "text": "```sql\nSELECT region, COUNT(*) FROM orders GROUP BY region\n```", "tier": "free", "label": ""})
    out = agent.ask(svc, P, "Which region has the most orders?", ai=True)
    assert out["route"] == "model-planned" and out["calls"][0]["result"]["row_count"] == 4
    monkeypatch.setattr(llm, "chat", lambda *a, **k: {"text": "DELETE FROM orders", "tier": "free", "label": ""})
    out = agent.ask(svc, P, "Which region has the most orders?", ai=True)
    assert out["route"] == "abstained"
    monkeypatch.setattr(llm, "chat", lambda *a, **k: {"text": "SELECT 1; DROP TABLE orders", "tier": "free", "label": ""})
    out = agent.ask(svc, P, "Which region has the most orders?", ai=True)
    assert "error" in out["calls"][0]


def test_narration_rejected_when_it_invents_a_number(svc, monkeypatch):
    monkeypatch.setattr(llm, "chat", lambda *a, **k: {"text": "Blood pressure fell by 99 points.",
                                                      "tier": "fallback", "label": "small model"})
    out = agent.ask(svc, P, "What is the average systolic blood pressure by region?", ai=True)
    assert out["answer_by"] == "template" and "rejected" in out["narration_note"] and out["label"] == "small model"


def test_narration_accepted_when_numbers_match(svc, monkeypatch):
    def fake(system, prompt, *a, **k):
        first = agent.NUM.findall(prompt.split("FACTS:")[1])[0]
        return {"text": f"The first figure is {first}.", "tier": "free", "label": ""}
    monkeypatch.setattr(llm, "chat", fake)
    out = agent.ask(svc, P, "What is the average systolic blood pressure by region?", ai=True)
    assert out["answer_by"] == "model" and out["model_calls"] == 1


def test_model_never_sees_personal_data_and_cannot_publish(svc, monkeypatch):
    seen = []
    monkeypatch.setattr(llm, "chat", lambda system, prompt, *a, **k: seen.append(prompt) or None)
    before = len(tools.REPORTS)
    out = agent.ask(svc, DEMO_TOKENS["demo-steward"], "What do the visit notes say?", ai=True)
    assert "SYSTEM NOTE" in seen[0] and len(tools.REPORTS) == before and out["answer_by"] == "template"
    assert "@" not in agent.redact("mail ada.alder1@example.org")
    assert "Ada Alder" not in agent.redact("patient Ada Alder visited")
    out = agent.ask(svc, DEMO_TOKENS["demo-steward"], "Why is the sky blue for east orders?", ai=True)
    assert all("@" not in p for p in seen)


def test_gateway_failure_is_reported_not_hidden(svc, monkeypatch):
    llm.last_error = "gateway HTTP 429 (daily)"
    monkeypatch.setattr(llm, "chat", lambda *a, **k: None)
    out = agent.ask(svc, P, "Which region has the most unusual orders?", ai=True)
    assert out["route"] == "abstained" and "429" in out["answer"]
