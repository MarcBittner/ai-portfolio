from fastapi.testclient import TestClient

from golive import retrieval
from golive.api import app

client = TestClient(app)


def setup_function():
    client.post("/api/reset")


def put(path, body):
    r = client.put(f"/api/engagements/{path}", json=body)
    assert r.status_code == 200, r.text
    return r.json()


def pension_report():
    return client.get("/api/engagements/pension/evaluation").json()


def test_superseded_guidance_fails_the_release_test():
    report = pension_report()
    assert not report["passed"]
    age = report["cases"][0]
    assert not age["passed"] and "2019" in age["why"]


def test_loose_refusal_fails_the_release_test():
    report = client.get("/api/engagements/farm/evaluation").json()
    assert report["refused_right"] < report["refusable"] and not report["passed"]


def test_current_documents_and_stricter_refusal_pass_it():
    put("pension/settings", {"min_score": 1.5, "current_only": True})
    report = pension_report()
    assert report["passed"], [c for c in report["cases"] if not c["passed"]]


def test_too_strict_refuses_questions_the_guidance_covers():
    put("pension/settings", {"min_score": 8, "current_only": True})
    report = pension_report()
    assert not report["passed"] and report["answered_right"] == 0


def test_go_live_needs_every_check():
    put("pension/settings", {"min_score": 1.5, "current_only": True})
    h = {"monitoring": True, "owner": True, "runbook": True, "trained": 2, "human_review": False}
    assert not put("pension/handover", h)["decision"]["go"]
    assert put("pension/handover", {**h, "human_review": True})["decision"]["go"]
    record = client.post("/api/engagements/pension/decision", json={"note": "agreed"}).json()["record"]
    assert record[0]["outcome"] == "Go live" and record[0]["open"] == []


def test_design_follows_what_the_government_team_said():
    facts = {"data_rule": "cloud_ok", "connectivity": "good", "decision": "advice", "languages": 1}
    hosted = put("clinic/facts", facts)["brief"]
    assert "Hosted" in hosted["choices"][0]["choice"]
    local = put("clinic/facts", {**facts, "data_rule": "in_country", "connectivity": "intermittent"})["brief"]
    assert "inside the country" in local["choices"][0]["choice"]
    assert "offline sync queue" in local["shared_components"]


def test_changing_the_lead_changes_the_risks():
    def clinic():
        return next(e for e in client.get("/api/team").json()["engagements"] if e["id"] == "clinic")

    assert any("booked" in r for r in clinic()["risks"])
    put("clinic/lead", {"engineer": "lindi"})
    assert not any("booked" in r or "not in" in r for r in clinic()["risks"])
    assert client.put("/api/engagements/clinic/lead", json={"engineer": "nobody"}).status_code == 422


def test_model_text_is_used_only_when_the_source_supports_it(monkeypatch):
    docs = [{"id": "d", "title": "Age", "text": "The pension is payable from age 65.", "superseded": False}]
    monkeypatch.setattr(retrieval, "_model_text", lambda q, s: "The pension age is 60.")
    assert retrieval.answer("pension age", docs, 0.1, True).written_by == "extract"
    monkeypatch.setattr(retrieval, "_model_text", lambda q, s: "The pension is payable from age 65.")
    assert retrieval.answer("pension age", docs, 0.1, True).written_by == "model"


def test_page_and_health():
    assert client.get("/health").json() == {"status": "ok"}
    assert "go-live" in client.get("/").text
