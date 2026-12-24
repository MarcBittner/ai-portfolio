"""What the desk must not say: a fault that is only its own misreading, or a readiness that nobody checked."""
import json

import pytest

from itemdesk import ai, form
from itemdesk.items import InputError, Item, check, enemies, parse
from itemdesk.main import client_message


def item(stem, options, key="A"):
    return Item("X", "D", "Apply", stem, tuple(options), key)


@pytest.mark.parametrize(("stem", "options"), [
    # 43.2 minutes less 20, and 7 x 2 x 3: the stem holds a number the plain formula has no place for.
    ("A service has an SLO of 99.9% over 30 days. How many minutes of error budget remain after an outage of 20 minutes?", ["23.2", "43.2", "20", "63.2"]),
    ("Severity is 7, occurrence is 4 and detection is 3. After an action, occurrence falls to 2. What is the new RPN?", ["42", "84", "14", "12"]),
    # Numbers this code cannot place.
    ("A process has a rate of 5 and a WIP of 20 items. What is the expected lead time?", ["4 days", "100 days", "15 days", "1 day"]),
    ("A process runs at a sigma level of 6. What is the DPMO with the 1.5 sigma shift?", ["3.4", "233", "6,210", "66,807"]),
    ("How long is a sprint in a team that uses 2-week iterations?", ["2 weeks", "4 weeks", "1 week", "3 weeks"]),
    # Numbers in the stem, words in the options.
    ("A process has 3 steps. What does takt time tell the team?", ["The pace of demand", "The longest step", "The total wait", "The staff"]),
    ("A process goes from 6,210 to 233 DPMO. What does the higher sigma level mean?", ["Fewer defects", "More defects", "A wider spread", "A lower mean"]),
])
def test_a_sound_item_that_cannot_be_worked_out_goes_to_a_person_and_is_not_called_wrong(stem, options):
    r = check(item(stem, options))
    assert r.state == "confirm" and not [f for f in r.findings if f.fix != "note"]


def test_a_read_line_settles_which_numbers_count():
    i = Item("X", "D", "Apply", "Line 7 has severity 8, occurrence 3 and detection 5. What is the RPN?", ("120", "16", "24", "40"), "A")
    assert check(i).state == "confirm" and "7" in check(i).findings[0].text
    assert check(Item(**{**i.__dict__, "read": "severity=8"})).state == "clean"


@pytest.mark.parametrize(("stem", "options"), [
    ("Available time is 450 minutes per shift and customer demand is 90 units per shift. What is the takt time?", ["5 minutes", "0.2 minutes", "40 minutes", "90 minutes"]),
    ("In a sample of 200 loan applications there were 30 defects. Each application has 15 opportunities for error. What is the DPMO?", ["10,000", "150,000", "1,000", "100"]),
    ("The specification limits are 10 and 20, the mean is 16 and the standard deviation is 1. What is the Cpk?", ["1.33", "1.67", "2.0", "0.67"]),
    ("A team had 12 failed deployments out of 80 deployments. What is the change failure rate?", ["15%", "85%", "12%", "17.6%"]),
    ("A process has 20 items of WIP and an exit rate of 5 items per day. What is the average lead time?", ["4 days", "100 days", "0.25 days", "15 days"]),
    ("A process has 4 steps with yields of 0.98, 0.95, 0.99 and 0.97. What is the rolled throughput yield?", ["0.894", "0.9725", "0.95", "0.97"]),
])
def test_usual_wordings_are_worked_out(stem, options):
    assert check(item(stem, options)).state == "clean"


def test_zero_minutes_do_not_make_an_unchecked_item_ready():
    r = check(item("Which document states the goal?", ["Charter", "Plan", "Map", "Chart"]))
    p = form.plan([r], [], {"D": 1}, {}, form.DEFAULT_MINUTES | {"confirm": 0}, 1, set())
    assert p["ready"] == 0 and [w["id"] for w in p["work"]] == ["X"]


def test_too_long_or_too_large_is_said_and_not_cut_or_hung():
    text = "Item: X\nDomain: D\nLevel: Apply\nStem: {}\nA) 1\nB) 2\nC) 3\nD) 4\nKey: A"
    with pytest.raises(InputError, match="longer than 1,500"):
        parse(text.format("1" * 190_000))
    for stem in ("9" * 400 + " DPMO. What is the sigma level?", f"Severity {'9' * 200}, occurrence {'9' * 200} and detection 5. What is the RPN?",
                 "within 3 minutes at " + "9" * 400 + "% confidence. What sample size?"):
        batch = parse(text.format(stem))
        assert check(batch[0]).state == "confirm"
        json.dumps(check(batch[0]).worked and check(batch[0]).worked.values, allow_nan=False)
        enemies(batch)


GB5 = item("A process runs at 6,210 DPMO. What is its sigma level?", ["1.0", "2.5", "4.0", "5.5"], "C")


@pytest.mark.parametrize("content", [None, 5, ["x"]])
def test_a_model_answer_without_text_falls_back(content):
    assert ai.draft(GB5, [], chat=lambda s, p: (content, "m"))["by"] == "rules"


def test_a_draft_may_not_move_the_right_answer_to_the_other_reading():
    said = json.dumps({"stem": "A process runs at 6,210 DPMO. What is its sigma level without a shift?", "options": GB5.options, "key": "B"})
    got = ai.draft(GB5, [], chat=lambda s, p: (said, "m"))
    assert got["by"] == "rules" and "right answer" in got["why"] and got["item"].key == "C"


def test_a_refusal_is_a_plain_sentence():
    first = {"loc": ("body", "need"), "type": "too_long", "msg": "Dictionary should have ...", "ctx": {"max_length": 15}}
    assert client_message(first) == "The part 'need' is too long. The limit is 15."
