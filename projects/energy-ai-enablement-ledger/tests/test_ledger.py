import pytest
from fastapi.testclient import TestClient

from ledger import engine, llm
from ledger.api import app
from ledger.data import GOLDEN

client = TestClient(app)


@pytest.fixture(autouse=True)
def no_gateway(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)


def verdicts(fixed=frozenset()):
    return {r["id"]: r["verdict"] for r in engine.ledger(fixed)["rows"]}


def test_each_decision():
    assert verdicts() == {
        "ticket-triage": "Scale", "event-reports": "Fix quality", "incident-notes": "Stop",
        "coding-assistant": "Scale", "program-search": "Fix adoption", "meeting-actions": "Retire",
    }


def test_one_failed_safety_case_stops_a_high_pass_rate():
    r = next(r for r in engine.ledger()["rows"] if r["id"] == "incident-notes")
    assert r["pass_rate"] >= 90 and r["verdict"] == "Stop"


def test_fix_changes_the_decision():
    v = verdicts({"incident-notes", "event-reports"})
    assert v["event-reports"] == "Scale" and v["incident-notes"] == "Scale"


def test_platform_backlog_lists_only_duplicated_capabilities():
    backlog = engine.platform()
    assert backlog[0]["capability"] == "eval harness" or len(backlog[0]["own_copy"]) >= 3
    assert all(len(p["own_copy"]) >= 2 for p in backlog)
    assert "audit log" not in {p["capability"] for p in backlog}


def test_keyword_rule_answers_every_golden_case():
    assert [engine.keyword_queue(c["report"]) for c in GOLDEN] == [c["want"] for c in GOLDEN]


def phases(built=frozenset()):
    return {i["id"]: i["phase"] for i in engine.roadmap(built)}


def test_roadmap_waits_for_shared_parts():
    assert phases()["jira-from-slack"] == "First 90 days"
    assert phases()["household-replies"] == "Months 4 to 6"
    assert phases({"personal data redaction", "eval harness"})["household-replies"] == "First 90 days"


def test_device_control_never_ships_early():
    assert phases(set(engine.BUILDABLE))["dispatch-advisor"] == "Months 7 to 12"


def test_unknown_shared_part_is_refused():
    assert client.post("/api/roadmap", json={"built": ["nope"]}).status_code == 404


def test_unknown_fix_is_refused():
    assert client.post("/api/ledger", json={"fixed": ["coding-assistant"]}).status_code == 404


def test_live_eval_without_model_is_labelled():
    results = [client.post("/api/live-eval", json={"index": i}).json() for i in range(len(GOLDEN))]
    assert all(not r["by_model"] and "keyword" in r["source"] for r in results)
    assert client.post("/api/live-eval", json={"index": 99}).status_code == 422


def test_ambiguous_model_answer_fails():
    assert engine.parse_queue("hazard or battery") is None
    assert engine.parse_queue("Charger.") == "charger"


def test_advice_with_a_figure_is_discarded(monkeypatch):
    monkeypatch.setattr(llm, "chat", lambda *a, **k: {"text": "We saved $282 a week.", "tier": "x", "label": "x"})
    out = client.post("/api/update", json={"fixed": []}).json()
    assert out["advice"] == "" and "cost $" in out["text"]


def test_advice_without_figures_is_kept(monkeypatch):
    monkeypatch.setattr(llm, "chat", lambda *a, **k: {"text": "Fix the incident summaries first.", "tier": "x", "label": "x"})
    assert client.post("/api/update", json={"fixed": []}).json()["advice"] == "Fix the incident summaries first."


def test_pages():
    assert client.get("/health").json()["status"] == "ok"
    assert "AI enablement ledger" in client.get("/").text
