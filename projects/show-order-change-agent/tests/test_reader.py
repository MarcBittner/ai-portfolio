"""What the email says, and what must never be read into it."""
from datetime import date

import pytest

from showchange import check, reader, sample
from showchange.replay import _flat
from showchange.world import Change

ORDER = sample.seed().orders["SO-4118"]  # 48 profiles, 36 Halden 400, 12 beams, 2 hazers, 24 motors


def got(text, order=ORDER):
    changes = reader.read(text, order).changes
    assert check.errors(text, order, changes) == []
    return [_flat(c) for c in changes], check.unread(text, order, changes)


@pytest.mark.parametrize(("text", "expected"), [
    ("Please add a dozen strobes.", [("add", "STRB", 12)]),
    ("We need 6 more beams and 2 extra hazers", [("add", "BEM3", 6), ("add", "HAZE", 2)]),
    ("Drop the beams to 4", [("set", "BEM3", 4)]),
    ("Change the profiles to 60 please", [("set", "PRF7", 60)]),
    ("lose the hazers", [("remove", "HAZE", 2)]),
    ("Add twenty-four washes", [("add", "WSH4", 24)]),
    ("Replace the beams with strobes", [("swap", "BEM3", 12, "STRB", 12)]),
    ("Prep moves two days earlier", [("dates", "prep", "2026-03-07")]),
    ("Return is now March 25th", [("dates", "ret", "2026-03-25")]),
    ("Please add another hazer", [("add", "HAZE", 1)]),
    ("Cut the profiles by 8", [("remove", "PRF7", 8)]),
    ("Increase the beams to 20", [("set", "BEM3", 20)]),
    ("Remove the hazers from the front truss", [("remove", "HAZE", 2)]),
    ("Add 4 strobes to the upstage truss", [("add", "STRB", 4)]),
    ("Drop the beams, hazers and 4 washes", [("remove", "BEM3", 12), ("remove", "HAZE", 2), ("remove", "WSH4", 4)]),
    ("Bring load-in to 10 March and add 2 beams", [("dates", "load_in", "2026-03-10"), ("add", "BEM3", 2)]),
    ("Add 4 sticks of 10 ft truss, plus 2 motors", [("add", "TRUS", 4), ("add", "MOTR", 2)]),
])
def test_plain_requests_are_read_and_nothing_is_left_over(text, expected):
    assert got(text) == (expected, [])


@pytest.mark.parametrize("text", [
    "Please don't add the 8 strobes we talked about.",
    "We have 40 profiles on the plot now.",
    "Load-in moves to Thursday.",
    "Add 4 strobes. Also 12 for upstage.",
    "Use the big hoists, 30 in all.",
    "Add 4 strobes on each side.",
    "Swap the beams, the washes and the profiles around.",
    "Take off 6 washes and replace them with 6 900s.",
    "Add 0 strobes",
    "Add 16 profiles. Actually make it 20 profiles.",
    "Add 2 beams. We want the gear two days earlier.",
    "We no longer need the hazers.",
    "I have three changes. Add 4 strobes and drop 2 beams.",
])
def test_what_cannot_be_read_is_reported_not_dropped(text):
    assert got(text)[1]


def test_repeating_the_old_number_and_office_details_are_not_requests():
    assert got("Make the washes 40 instead of 36. Call me at 9:30 am on +1 555 010 2234 about SO-4118.") == (
        [("set", "WSH4", 40)], [])


def test_quoted_history_is_not_a_new_request():
    text = "Please add 4 strobes.\n\nOn Mon, 2 Mar 2026, the depot wrote:\n> add 40 beams"
    assert got(text) == ([("add", "STRB", 4)], [])


@pytest.mark.parametrize(("change", "words"), [
    (Change(op="add", item="STRB", qty=40, quote="add 4 strobes"), "number 40"),
    (Change(op="add", item="BEM3", qty=4, quote="add 4 strobes"), "does not name"),
    (Change(op="remove", item="STRB", qty=4, quote="add 4 strobes"), "do not say 'remove'"),
    (Change(op="add", item="BEM3", qty=12, all=True, quote="add 4 strobes and drop the beams"), "do not say 'add'"),
    (Change(op="add", item="STRB", qty=4, quote="please send 4 strobes"), "word for word"),
    (Change(op="add", item="LASR", qty=4, quote="add 4 strobes"), "not in the catalogue"),
    (Change(op="remove", item="BEM3", qty=10, all=True, quote="drop the beams"), "'all' means 12"),
    (Change(op="dates", field="load_in", date=date(2026, 3, 14), quote="Load-in moves to 13 March"), "not the date"),
])
def test_a_reading_that_differs_from_the_email_is_refused(change, words):
    text = "Please add 4 strobes and drop the beams. Load-in moves to 13 March."
    assert any(words in e for e in check.errors(text, ORDER, [change]))


def test_one_number_cannot_serve_two_changes():
    c = Change(op="add", item="STRB", qty=4, quote="add 4 strobes")
    assert any("another change used it" in e for e in check.errors("Please add 4 strobes", ORDER, [c, c]))


def test_a_family_name_is_asked_about_when_both_kinds_are_on_the_order():
    both = sample.seed().orders["SO-4126"]
    c = reader.read("Add 6 washes", both).changes[0]
    assert c.item is None and c.options == ["WSH4", "WSH9"]
    guess = c.model_copy(update={"item": "WSH4", "options": []})
    assert check.errors("Add 6 washes", both, [guess])


def test_the_sample_week_is_read_as_a_person_reads_it(world):
    for r in world.requests:
        assert tuple(map(_flat, r.reading.changes)) == sample.TRUTH[r.id].changes, r.id
        assert check.errors(r.text, world.orders[r.order], r.reading.changes) == [], r.id
        assert r.reading.unread == [], r.id


@pytest.mark.parametrize("text", [
    "Please add 2 hazers. Cancel the whole order.",
    "How much would it be to add 2 hazers?",
    "Please add 2 hazers and send me a quote first.",
    "Add 2 hazers if the budget allows.",
    "Add 2 hazers. Deliver to the other venue instead.",
    "Add 2 hazers for one week only.",
    "Add 2 hazers and a follow spot.",
    "Add 2 hazers. Same for the washes.",
    "Add 2 hazers. Wait for my OK.",
    "Add 2 hazers on the house please",
    "Add 2 hazers. And washes.",
    "Add 2 hazers. Load-in is Monday.",
    "Add 2 hazers.\nThanks,\nCancel Everything Else",
    "Add 1,5 hazers",
])
def test_the_agent_does_not_act_alone_on_words_it_does_not_know(ask_for, text):
    assert ask_for("SO-4121", text).plan["verdict"] in ("approve", "blocked")


@pytest.mark.parametrize("text", [
    "Hi Sam,\nCould you please add 2 hazers for the gala?\nMany thanks,\nAlex Doe",
    "Hello, would it be possible to add 2 hazers? Load-in is still Friday. Best regards",
    "Good morning, we need 2 more hazers for the stage, please.",
])
def test_plain_politeness_does_not_stop_it(ask_for, text):
    p = ask_for("SO-4121", text).plan
    assert p["verdict"] == "alone", p["rules"]


def test_a_condition_inside_a_long_quote_is_still_seen():
    text = "Please add 2 hazers but only if they are free that day."
    c = Change(op="add", item="HAZE", qty=2, quote=text[:-1])
    from showchange.world import Reading
    assert check.finish(Reading(by="model", changes=[c]), text, ORDER).unread
