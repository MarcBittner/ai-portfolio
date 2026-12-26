import asyncio
import json

import pytest

from launchload import note
from launchload.engine import describe, search
from launchload.main import SAMPLE
from launchload.model import Scenario

S = Scenario.model_validate(SAMPLE)
ORDER, _ = search(S)
FACTS = note.facts(S, describe(S, [i.id for i in S.items], False, False), describe(S, ORDER, True))


def good():
    return {"opening": f"Today's plan would leave {FACTS['late_today']:,} prescriptions late. This one leaves none.",
            "launches": {"skin": "Starts 8 Feb as promised.", "weight": "Starts 1 Mar as promised.",
                         "health": "Moves from 5 Apr to 3 May, because the claim connection is not ready.",
                         "employer": "Moves from 15 Mar to 17 May."},
            "ask": "Please approve the two new dates."}


def test_a_true_draft_passes():
    assert note.problem(good(), FACTS) == ""


@pytest.mark.parametrize("change, says", [
    ({"health": "Moves to 26 Apr."}, "26 apr"),
    ({"health": "Moves from 5 Apr to April 26."}, "26 apr"),
    ({"health": "Moves to 2027-04-26, not 3 May."}, "2027-04-26"),
    ({"health": "Moves to 17 May and 3 May."}, "17 may"),
    ({"health": "Moves to a later week."}, "3 May"),
    ({"health": "Moves from 5 Apr to 3 May at 60% volume."}, "60"),
    ({"skin": "Starts 8 Feb, guaranteed."}, "guarantee"),
    ({"skin": "Starts 8 Feb with twenty engineers."}, "twenty"),
])
def test_a_wrong_line_is_refused(change, says):
    draft = good()
    draft["launches"].update(change)
    assert says in note.problem(draft, FACTS)


def test_a_missing_launch_a_date_in_the_opening_and_a_wrong_total_are_refused():
    draft = good()
    del draft["launches"]["employer"]
    assert "Employer benefit program" in note.problem(draft, FACTS)
    assert note.problem({**good(), "opening": "It starts on 3 May."}, FACTS)
    assert "20,000" in note.problem({**good(), "opening": "Today's plan leaves 20,000 late."}, FACTS)
    assert note.problem({**good(), "ask": "Approve 5 new hires."}, FACTS)
    assert note.problem([], FACTS) and note.problem({"opening": 3}, FACTS)


def write(reply):
    async def chat(system, prompt):
        if isinstance(reply, Exception):
            raise reply
        return reply, "test-model"
    return asyncio.run(note.write(FACTS, chat))


def test_model_text_is_used_only_when_it_passes():
    out = write("```json\n" + json.dumps(good()) + "\n```")
    assert out["source"] == "model" and "3 May" in out["text"]
    bad = good()
    bad["launches"]["health"] = "Moves to 26 Apr."
    out = write(json.dumps(bad))
    assert out["source"] == "rules" and "26 apr" in out["reason"] and "3 May" in out["text"]


def test_model_gone_or_talking_nonsense_gives_the_rule_note():
    for reply in (OSError("down"), "Sure! Here you go", "[1, 2]", ""):
        out = write(reply)
        assert out["source"] == "rules" and out["reason"]
        assert f"{FACTS['late_today']:,}" in out["text"]
    out = asyncio.run(note.write(FACTS, None))
    assert out["source"] == "rules" and "No model is connected" in out["reason"]


def test_rule_note_says_what_the_safe_plan_costs():
    text = note.rule_text(FACTS)
    cost = FACTS["net_today"] - FACTS["net_plan"]
    assert cost > 0 and f"${cost:,}" in text
    for name in ("Rebuild the patient app as one codebase", "Rebuild the insurance claim connection"):
        assert name in text
