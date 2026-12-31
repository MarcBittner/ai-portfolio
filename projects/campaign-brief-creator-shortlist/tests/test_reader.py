import json

import pytest

from shortlist import reader
from shortlist.conditions import TOPICS

SAMPLES = {s["id"]: s["brief"] for s in reader.samples()}


@pytest.mark.parametrize("sample", ["shoe", "cream", "budget"])
def test_each_sample_shows_its_recorded_answer_and_it_passes_the_check(sample):
    cond, source, note = reader.read(SAMPLES[sample])
    assert source == "recorded" and note == ""
    assert cond.topic in TOPICS


def test_the_recorded_cream_answer_divides_the_total_budget():
    cond, _, _ = reader.read(SAMPLES["cream"])
    assert (cond.country, cond.max_fee, cond.rival, cond.min_adults) == ("US", 6000, "skincare", 70)


def test_changed_text_is_read_by_rules():
    text = SAMPLES["shoe"].replace("$2,500", "$4,000").replace("United States", "Canada")
    cond, source, _ = reader.read(text)
    assert source == "rules"
    assert (cond.country, cond.max_fee, cond.rival, cond.topic) == ("CA", 4000, "running shoes", "Running")
    assert "$" not in cond.looking_for and "Canada" not in cond.looking_for


def test_rules_read_exclusions_and_a_total_budget():
    cond, _, _ = reader.read(
        "We sell oat bars. Budget $20,000 for ten creators. No one who posts about diet pills or wine. "
        "At least 85% of followers over 18."
    )
    assert cond.max_fee == 2000 and cond.leave_out == ["alcohol", "diet products"] and cond.min_adults == 85


def answer(**change):
    base = {"country": "US", "min_share": 40, "topic": "Running", "max_fee": 2500, "rival": None, "leave_out": [],
            "min_adults": 0, "looking_for": "trail running"}
    return json.dumps(base | change)


BRIEF = "Trail shoe, United States, up to $2,500 each."


def test_a_model_answer_that_passes_is_used():
    cond, source, _ = reader.read(BRIEF, ask=lambda text: answer())
    assert source == "model" and cond.max_fee == 2500


@pytest.mark.parametrize("bad", [
    "Sure! Here are your conditions.",
    answer(max_fee=9000),
    answer(topic="Sports"),
    answer(country="FR"),
    answer(rival="running shoes"),
    answer(leave_out=["alcohol"]),
    answer(min_adults=80),
    answer(min_share=75),
    answer(looking_for="x" * 400),
])
def test_a_model_answer_that_fails_the_check_falls_back_to_rules_and_says_why(bad):
    cond, source, note = reader.read(BRIEF, ask=lambda text: bad)
    assert source == "rules" and note and cond.max_fee == 2500


def test_a_dead_gateway_falls_back_to_rules():
    def ask(text):
        raise OSError("refused")

    cond, source, note = reader.read(BRIEF, ask=ask)
    assert source == "rules" and "did not answer" in note


def test_rules_cut_what_the_brief_does_not_want_from_the_search_line():
    cond = reader.by_rules("We want people who run on muddy hills, not on a treadmill. US audience.")
    assert "muddy hills" in cond.looking_for and "treadmill" not in cond.looking_for
