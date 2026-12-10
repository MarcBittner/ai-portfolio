from fastapi.testclient import TestClient

from aitriage import cases, note
from aitriage.api import app
from aitriage.rules import RULES, self_test

client = TestClient(app)


def test_every_rule_fires_and_stays_quiet():
    for r in RULES:
        assert self_test(r) == {"fires": True, "quiet": True}, r["id"]


def test_all_attacks_caught_no_false_alarms():
    e = cases.evaluation()
    assert (e["caught"], e["attacks"], e["false_alarms"]) == (4, 4, 0)


def test_verdicts_and_injection():
    by = {c["principal"]: c for c in cases.build()}
    assert by["role/support-agent"]["verdict"] == "contain"
    assert by["role/support-agent"]["injected"]
    assert by["role/code-review-agent"]["verdict"] == "investigate"


def test_injected_text_never_reaches_the_model():
    for c in cases.build():
        assert "ignore previous" not in note.facts_for_model(c).lower()


def test_note_check_rejects_invented_evidence():
    c = cases.build()[0]
    assert note.check(note.template(c), c) == []
    bad = note.draft(c, simulate_bad=True)
    assert bad["source"] == "template" and "ev-999" in bad["why"]
    assert note.check("Something happened.", c) == ["cites no event"]


def test_no_model_falls_back_to_template(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    assert note.draft(cases.build()[0])["source"] == "template"


def test_containment_needs_approval():
    c = client.get("/api/cases").json()["cases"][0]
    body = {"case_id": c["id"], "action_id": c["actions"][0]["id"]}
    h = {"x-session": "t1"}
    assert client.post("/api/act", json=body | {"step": "apply"}, headers=h).json()["ok"] is False
    assert client.post("/api/act", json=body | {"step": "approve"}, headers=h).json()["ok"]
    assert client.post("/api/act", json=body | {"step": "apply"}, headers=h).json()["message"] == "applied (simulated)"


def test_pages():
    assert client.get("/health").status_code == 200
    assert "AI-agent alert triage" in client.get("/").text
    assert len(client.get("/api/rules").json()) == len(RULES)
    assert client.get("/api/identities").status_code == 200
