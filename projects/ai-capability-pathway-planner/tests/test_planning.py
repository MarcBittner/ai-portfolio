import pytest
from fastapi.testclient import TestClient

from pathways import data, discovery, planning
from pathways.api import app

client = TestClient(app)


def row(cap="agent_supervision", pop="leaders", level=3, **extra):
    return {"note": 1, "quote": "q", "capability": cap, "population": pop, "level": level, "decision": "",
            "measure": "", **extra}


@pytest.fixture(autouse=True)
def no_gateway(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)


@pytest.mark.parametrize("key", data.EMPLOYERS)
def test_rules_read_every_note(key):
    notes = data.EMPLOYERS[key][2]
    found, unread = discovery.by_rules(notes)
    assert not unread
    assert [r["quote"] for r in found] == notes


def test_model_lines_are_checked_and_quotes_come_from_notes():
    notes = data.EMPLOYERS["cedarline"][2]
    reply = "1|ai_basics|knowledge|1\n2|made_up|knowledge|2\n99|evaluation|technical|3\n3|agent_supervision|robots|2"
    out = discovery.extract(notes, chat=lambda s, p: (reply, "test model"))
    assert [r["read_by"] for r in out["requirements"]] == ["rules"] * 6
    assert [r["quote"] for r in out["requirements"]] == notes
    assert "agreed on 1, differed on 0" in out["source"]


def test_model_disagreement_is_offered_and_unread_notes_are_filled():
    notes = ["Claims adjusters want a writing assistant.", "Morale in the night team is low."]
    reply = "1|evaluation|technical|3\n2|workflow_redesign|frontline|1"
    first, second = discovery.extract(notes, chat=lambda s, p: (reply, "test model"))["requirements"]
    assert first["capability"] == "ai_basics"
    assert first["second"]["capability"] == "evaluation"
    assert second["read_by"] == "model" and second["quote"] == notes[1]


def test_model_failure_falls_back_to_rules():
    def down(system, prompt):
        raise OSError("down")

    out = discovery.extract(data.EMPLOYERS["brightwater"][2], chat=down)
    assert out["source"].startswith("Keyword rules")
    assert len(out["requirements"]) == 6


def test_coverage_states():
    assert planning.coverage(row("ai_basics", "frontline", 1))["status"] == "Covered"
    assert planning.coverage(row("output_checking", "frontline", 2))["status"] == "Adapt"
    assert planning.coverage(row())["status"] == "Develop"


def test_approval_is_refused_until_gaps_and_measures_are_set():
    res = client.post("/api/blueprint/approve", json={"rows": [row()]})
    assert res.status_code == 409
    assert len(res.json()["detail"]) == 2
    ok = client.post("/api/blueprint/approve", json={"rows": [row(decision="develop", measure="m")]})
    assert ok.json()["pathway"][0]["tiers"]["Applied"] == ["Supervising AI agents (Advanced): new build"]


def test_cannot_adapt_what_does_not_exist():
    assert "nothing to adapt" in planning.blockers([row(decision="adapt", measure="m")])[0]


def test_effectiveness_calls():
    calls = {p["title"]: p["call"] for p in client.get("/api/portfolio").json()}
    assert calls["Spreadsheet-to-AI primer"] == "Retire"
    assert calls["Responsible AI in practice"] == "Improve"
    assert calls["AI at Work essentials"] == "Keep"


def test_roadmap_has_each_item_once_and_weights_reorder_it():
    by_demand = client.get("/api/roadmap?demand=5&edge=0&value=0&evidence=0").json()
    by_edge = client.get("/api/roadmap?demand=0&edge=5&value=0&evidence=0").json()
    names = [i["action"] for i in by_demand]
    assert len(names) == len(set(names))
    assert any(n.startswith("Develop: Supervising AI agents") for n in names)
    assert "Retire: Spreadsheet-to-AI primer" in names
    assert "Replace: AI strategy for managers" in names
    assert names != [i["action"] for i in by_edge]
    assert client.get("/api/roadmap?demand=9").status_code == 422


def test_unknown_values_and_pages():
    assert client.post("/api/blueprint", json={"rows": [row(cap="nope")]}).status_code == 422
    assert client.get("/health").status_code == 200
    assert "pathway planner" in client.get("/").text
    assert client.get("/app.js").status_code == 200
