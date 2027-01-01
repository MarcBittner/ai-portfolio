import json

import pytest

from nextstep import SETTINGS, draft
from nextstep.exports import DATA


def test_a_name_date_number_or_product_outside_the_facts_is_caught(desk):
    p = desk.propose("Halvern Castings", "proven")
    assert draft.check("Call Priya Raman by Friday, December 18.", p) == []
    for text, word in [("Call Priya Raman on Thursday.", "Thursday"), ("Ask for 30 minutes.", "30"),
                       ("I will bring Olaf.", "Olaf"), ("We also sell Planwise.", "Planwise"),
                       ("We save two hours.", "two"), ("See you tomorrow.", "tomorrow"), ("Meet at 10:00.", "10:00")]:
        assert word in draft.check(text, p), text


@pytest.mark.parametrize("setting", SETTINGS)
def test_a_shown_draft_is_the_recorded_one_or_says_why_not(desk, monkeypatch, setting):
    monkeypatch.delenv("DRAFT_MODEL_URL", raising=False)
    for firm in desk.firm_names:
        written = draft.write(desk.propose(firm, setting))
        assert written["source"] == "recorded" and not written["refused"], firm


def test_the_plain_template_passes_its_own_check(desk):
    for firm in desk.firm_names:
        p = desk.propose(firm, "proven")
        assert draft.check(draft.template(p), p) == []


def test_at_least_three_recorded_drafts_really_fail(desk):
    loose = json.loads((DATA / "loose_drafts.json").read_text())
    failing = [d for d in loose if draft.check(d["text"], desk.propose(d["firm"], d["setting"]))]
    assert len(failing) >= 3


def test_a_refused_draft_is_not_shown(desk, monkeypatch):
    monkeypatch.delenv("DRAFT_MODEL_URL", raising=False)
    p = desk.propose("Halvern Castings", "proven")
    written = draft.write(p, {draft.key_of(draft.prompt_for(p)): "Meet Olaf at 17:00."})
    assert written["source"] == "plain" and "Olaf" in written["refused"] and "Olaf" not in written["text"]


def test_a_gateway_that_fails_falls_back_to_the_recorded_answer_and_says_so(desk, monkeypatch):
    monkeypatch.setenv("DRAFT_MODEL_URL", "http://127.0.0.1:9")
    assert draft.write(desk.propose("Halvern Castings", "proven"))["source"] == "recorded"


def test_no_mail_draft_for_somebody_who_said_no(desk):
    for setting in SETTINGS:
        p = desk.propose("Corbel Bottling", setting)
        assert not p["mail_allowed"] and draft.kind_of(p) != "mail"
