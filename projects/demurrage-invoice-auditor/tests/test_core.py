import pytest

from demurrage_audit import ai, feeds, rules, truth
from demurrage_audit.desk import Desk, DeskError
from demurrage_audit.evaluate import evaluate


def sample():
    return rules.audit(feeds.ingest()["events"])


def test_eval_gate_passes():
    assert evaluate()["failures"] == []


def test_findings_add_up_to_each_disputed_amount():
    for r in sample()["lines"]:
        if r["verdict"] == "dispute":
            assert sum(f["amount"] for f in r["findings"]) == r["overcharge"]


def test_feed_health():
    h = feeds.ingest()["health"]
    assert h["repeats_dropped"] == 1
    assert [c["container"] for c in h["conflicts"]] == ["ZZZU1000008"]
    assert [u["code"] for u in h["unmapped"]] == ["Reefer plug check"]


@pytest.mark.parametrize("proposal", [
    {"type": "no_appointment", "from": "2026-11-01", "to": "2026-11-12"},
    {"type": "no_appointment", "from": "2026-11-12", "to": "2026-11-11"},
    {"type": "waive_everything", "from": "2026-11-11", "to": "2026-11-12"},
    {"type": "no_appointment", "from": "soon"},
    None,
])
def test_bad_model_proposals_are_refused(proposal):
    text = "No empty return appointments were available on November 11 and November 12, 2026."
    assert not ai.check_proposal(proposal, text)[0]


def test_notice_changes_the_total_only_after_a_named_person_applies_it():
    d = Desk()
    d.read("No empty return appointments were available on November 11 and November 12, 2026.")
    assert d.run()["totals"]["dispute"] == truth.SAMPLE_TOTALS["dispute"]
    with pytest.raises(DeskError):
        d.apply("  ")
    assert d.apply("Reviewer")["after"] == truth.AFTER_CONGESTION_NOTICE


def test_vague_notice_proposes_nothing():
    d = Desk()
    assert d.read("Some customers may see delays next week.")["proposal"] is None
    with pytest.raises(DeskError):
        d.apply("Reviewer")


def test_letter_checks():
    res = sample()
    assert ai.dispute_letter(res)["checks_passed"]
    assert not ai.check_letter("We dispute $3,640 and also $77.", res)[0]
    assert not ai.check_letter("We dispute $3,640 for ZZZU1000008.", res)[0]
    assert not ai.check_letter("We dispute this invoice.", res)[0]


def test_send_needs_a_draft_and_a_person_and_holds_review_lines():
    d = Desk()
    with pytest.raises(DeskError):
        d.send("Reviewer")
    d.draft()
    with pytest.raises(DeskError):
        d.send("")
    assert d.send("Reviewer")["held_for_review"] == ["L9"]
    with pytest.raises(DeskError):
        d.send("Reviewer")


def test_tampered_log_is_detected():
    d = Desk()
    d.draft()
    d.send("Reviewer")
    assert d.verify_chain()
    d.audit[0]["detail"] = "changed"
    assert not d.verify_chain()
