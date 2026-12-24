import copy

import pytest

from provenhours import note
from provenhours.note import Facts

from .facts import GOOD, facts


def problem(change) -> str:
    draft = copy.deepcopy(GOOD)
    change(draft)
    return note.problem(draft, Facts(**facts()))


def test_a_good_draft_passes_and_code_fills_in_the_numbers():
    f = Facts(**facts())
    assert note.problem(copy.deepcopy(GOOD), f) == ""
    text = note.fill(GOOD, f)["text"]
    assert "Teams claim 385 hours every four weeks. We can stand behind 38 hours." in text
    assert "Summaries free 63 hours, against 210 hours claimed." in text
    assert "Letters cost the team 25 hours" in text
    assert "{" not in text


@pytest.mark.parametrize("change, word", [
    (lambda d: d.update(opening="Teams claim {claimed} and 300 hours hold: {holds}."), "number"),
    (lambda d: d.update(opening="Teams claim {claimed}. Twenty hours more are close to {holds}."), "number"),
    (lambda d: d["works"][0].update(text="Summaries free {holds}, or four hours a person."), "number"),
    (lambda d: d["works"][0].update(text="Summaries free {holds}, about one hour a person."), "number"),
    (lambda d: d["works"][0].update(text="Summaries free {holds}, a gain of four weeks a year."), "number"),
    (lambda d: d["works"][0].update(text="Summaries free {holds}, or ½ of the claim."), "number"),
    (lambda d: d.update(opening="We can stand behind {holds}."), "claimed"),
    (lambda d: d["works"].append(d["not_yet"].pop()), "Contract clause search"),
    (lambda d: d["not_yet"].pop(), "Contract clause search"),
    (lambda d: d["works"].append({"task": "Invented work", "text": "It frees {holds}."}), "Invented work"),
    (lambda d: d["not_yet"][1].update(text="The search saves the team a lot of time."), "saving"),
    (lambda d: d["not_yet"][0].update(text="Letters are fine."), "lost"),
    (lambda d: d.update(next="We free up headcount with {plan_hours} for {plan_gain}."), "headcount"),
    (lambda d: d.update(next="Put in {plan_hours} for {plan_gain} and {bonus}."), "bonus"),
    (lambda d: d.update(works="none"), "form"),
    (lambda d: d.pop("next"), "form"),
])
def test_a_bad_draft_is_refused_with_the_reason(change, word):
    assert word in problem(change)


def test_saying_that_nothing_is_saved_is_allowed():
    assert problem(lambda d: d["not_yet"][1].update(text="No time saved can be shown yet for this.")) == ""


def test_a_task_name_with_a_digit_is_not_a_made_up_number():
    raw = facts()
    raw["tasks"][0]["task"] = "Form 1099 letters"
    draft = copy.deepcopy(GOOD)
    draft["works"][0] = {"task": "Form 1099 letters", "text": "Form 1099 letters free {holds}."}
    assert note.problem(draft, Facts(**raw)) == ""


def test_the_plain_text_passes_its_own_check_in_every_state():
    empty_plan = {"plan": [], "plan_hours": 0, "plan_gain": 0}
    nothing = facts(tasks=[facts()["tasks"][2]], holds=0, low=0, high=0, **empty_plan)
    loss = facts(tasks=[facts()["tasks"][1]], holds=-25, low=-39, high=-11)
    for raw in (facts(), nothing, loss):
        f = Facts(**raw)
        assert note.problem(note.plain(f), f) == ""
        assert "{" not in note.fill(note.plain(f), f)["text"]


def test_money_line_is_worked_out_by_code():
    # 38 h x $58 = $2,204; 40 seats x $30 = $1,200 = 20.7 h; the low end is 20 h, just short of it
    line = note.money(Facts(**facts()))
    assert "$2,204" in line and "$1,200" in line and "21 hours" in line
    assert "low end" in line and "does not cover" in line
    assert "covers the seats even at the low end" in note.money(Facts(**facts(low=21)))
    assert "does not cover the seats" in note.money(Facts(**facts(holds=10, low=5, high=15)))


def test_a_name_with_braces_cannot_reach_the_filler():
    raw = facts()
    raw["tasks"][0]["task"] = "{holds}{0}"
    f = Facts(**raw)
    assert note.fill(note.plain(f), f)["text"].count("(holds)(0)") >= 1


def test_the_name_of_the_period_is_not_a_made_up_number():
    text = "Over the next four weeks I put in {plan_hours} and expect {plan_gain} every four weeks."
    assert problem(lambda d: d.update(next=text)) == ""
