"""The routes, the refusals, and the checks on model drafts."""

import json

import pytest
from fastapi.testclient import TestClient

from breachdesk import drafts, report, rules
from breachdesk.api import app

client = TestClient(app)
FOUR = {"nature": "low", "recipient": "low", "viewed": "low", "mitigated": "low"}


def test_health_and_page():
    assert client.get("/health").status_code == 200
    assert "Who must be told?" in client.get("/").text
    assert client.get("/static/app.js").status_code == 200


def test_every_finding_shows_its_query_and_rows():
    timeline = client.post("/api/assess", json={}).json()["timeline"]
    for item in timeline:
        evidence = client.get(f"/api/evidence/{item['key']}").json()
        assert evidence["sql"].startswith("SELECT") and evidence["rows"] and evidence["kql"]
    assert client.get("/api/evidence/nothing").status_code == 404


def test_the_page_never_concludes_for_the_person():
    assert client.post("/api/assess", json=FOUR).json()["level"] == "breach"
    assert client.post("/api/assess", json={**FOUR, "conclude_low": True}).json()["level"] == "low"
    refused = client.post("/api/assess", json={"nature": "low", "conclude_low": True})
    assert refused.status_code == 422 and "all four" in refused.json()["detail"]


def test_encrypted_files_need_no_notice_but_the_contract_still_does():
    out = client.post("/api/assess", json={"encrypted": "all"}).json()
    assert out["level"] == "none"
    assert all([c["party"] for c in a["clocks"]] == ["contract"] for a in out["agencies"])


def test_unknown_choices_are_refused():
    assert client.post("/api/assess", json={"reader": "somebody"}).status_code == 422
    assert client.post("/api/replay", json={"steps": []}).status_code == 422
    assert client.post("/api/replay", json={"steps": ["delete_everything"]}).status_code == 422
    assert client.post("/api/draft", json={"kind": "letter"}).status_code == 422


def test_nothing_is_kept_between_visitors():
    first = client.post("/api/assess", json={}).json()["headline"]
    client.post("/api/assess", json={"download": "broke_off"})
    assert client.post("/api/assess", json={}).json()["headline"] == first


@pytest.mark.parametrize("agency", [None, "larkspur", "tamarack", "osprey"])
def test_every_draft_shown_passes_the_check(agency, monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    kind = "letter" if agency else "summary"
    assessment = report.assess(rules.Facts())
    out = drafts.draft(kind, assessment, agency)
    facts = drafts.findings(kind, assessment, agency)
    assert drafts.check(out["text"], facts, drafts.required(kind, facts)) == []


def test_the_rules_write_when_the_facts_change(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    out = client.post("/api/draft", json={"kind": "summary", "choices": {"download": "broke_off"}}).json()
    assert out["source"] == "rules" and "552" in out["text"]


def test_a_letter_holds_no_other_agencys_figures():
    facts = drafts.findings("letter", report.assess(rules.Facts()), "osprey")
    assert "538" not in json.dumps(facts) and "Larkspur" not in json.dumps(facts)


@pytest.mark.parametrize("bad", [
    "We counted 611 clients on November 10, 2026.",
    "612 clients. Tell them by January 11, 2027. November 10, 2026.",
    "612 clients, about twelve each, November 10, 2026.",
    "612 clients. November 10, 2026. There is no evidence of misuse.",
    "Clients were reached on November 10, 2026.",
])
def test_the_check_refuses(bad):
    assert drafts.check(bad, {"n": 612, "day": "November 10, 2026"}, [612, "November 10, 2026"])


def test_gateway_down_or_wrong_falls_back_to_the_rules(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:1")
    assessment = report.assess(rules.Facts())
    down = drafts.draft("summary", assessment)
    assert down["source"] == "rules" and "No model answer" in down["label"]
    monkeypatch.setattr(drafts, "_gateway", lambda url, text: "We found 9999 clients.")
    wrong = drafts.draft("summary", assessment)
    assert wrong["source"] == "rules" and "refused" in wrong["label"] and "9999" not in wrong["text"]


@pytest.mark.parametrize("choices", [
    {"encrypted": "all"},
    {"nature": "low", "recipient": "low", "viewed": "low", "mitigated": "low", "conclude_low": True},
])
def test_drafts_never_call_it_a_breach_when_the_page_does_not(choices):
    letter = client.post("/api/draft", json={"kind": "letter", "agency": "larkspur", "choices": choices}).json()["text"]
    assert "affected by a breach" not in letter
    summary = client.post("/api/draft", json={"kind": "summary", "choices": choices}).json()["text"]
    assert "risk factors" not in summary
