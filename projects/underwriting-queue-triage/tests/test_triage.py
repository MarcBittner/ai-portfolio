import pytest
from fastapi.testclient import TestClient

from uw_triage import data, gate, llm, note, rules
from uw_triage.api import app

client = TestClient(app)


@pytest.mark.parametrize("sid", list(data.LABELS))
def test_decision_matches_hand_label(sid):
    assert rules.assess(rules.by_id(sid))["decision"] == data.LABELS[sid]


def test_queue_puts_quotable_work_first():
    order = [rules.RANK[r["decision"]] for r in rules.queue()]
    assert order == sorted(order)


def test_gate_passes_safe_change_and_blocks_loosening_ones():
    assert gate.run("request-loss-runs")["passed"]
    broker = gate.run("trust-broker-note")
    assert not broker["passed"] and [f["id"] for f in broker["flips"]] == ["S-104"]
    skip = gate.run("skip-accumulation")
    assert not skip["passed"] and [f["id"] for f in skip["flips"]] == ["S-102"]
    assert skip["premium_on_wrong_terms"] == 61_000


def test_note_checks():
    r = rules.assess(rules.by_id("S-102"))
    assert note.check(note.template(r), r) == ""
    assert "G-03" in note.check("Decision: refer [G-03] [G-06].", r)
    assert "number" in note.check("Decision: refer, $63,400,000 and 99 claims [G-06].", r)
    assert "measured" in note.check("Decision: refer. Insured value exceeds $60M [G-06].", r)
    assert "approve" in note.check("Decision: refer, but approved [G-06].", r)
    assert "decision" in note.check("Looks good [G-06].", r)


def test_bad_model_note_is_replaced(monkeypatch):
    monkeypatch.setattr(llm, "chat", lambda *a, **k: llm.Reply("Decision: quote. Approved.", "free", "m"))
    out = note.write(rules.assess(rules.by_id("S-103")))
    assert out["rejected"] and out["note"].startswith("Decision: decline")


def test_templates_pass_their_own_checks():
    for r in rules.queue():
        assert note.check(note.template(r), r) == "", r["id"]


def test_loosening_override_needs_a_reason():
    url = "/api/submissions/S-103/decide"
    assert client.post(url, json={"action": "quote"}).json()["recorded"] is False
    assert client.post(url, json={"action": "quote", "reason": "brush cleared, inspection attached"}).json()["recorded"] is True
    assert client.post(url, json={"action": "decline"}).json()["recorded"] is True


def test_api():
    assert client.get("/health").json() == {"status": "ok"}
    assert client.get("/").status_code == 200
    assert len(client.get("/api/queue").json()["rows"]) == 10
    assert client.get("/api/gate/nope").status_code == 404
    assert client.post("/api/submissions/nope/note").status_code == 404
