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


TODAY = describe(S, [i.id for i in S.items], False)


def good():
    return {"launches": {"skin": "It is built in time and each step stays under 90%.",
                         "weight": "It is built in time.",
                         "health": "The insurance claim connection must be in use first.",
                         "employer": "The work for it is finished later."}}


def test_a_true_draft_passes():
    assert note.problem(good(), FACTS) == ""


@pytest.mark.parametrize("change, says", [
    ({"health": "Moves from 3 May to 5 Apr."}, "date"),
    ({"health": "Moves to April 26."}, "date"),
    ({"health": "Moves to 2027-04-26."}, "date"),
    ({"health": "It moves to June."}, "date"),
    ({"health": "It is ready in May."}, "date"),
    ({"health": "It runs at 60% volume."}, "60"),
    ({"employer": "The step would be at 15% of its limit."}, "15"),  # a day of the month is not a share
    ({"skin": "Its start is guaranteed."}, "guarantee"),
    ({"skin": "It needs twenty engineers."}, "twenty"),
    ({"skin": "It is two weeks late."}, "two"),
    ({"skin": " "}, "left out Skin care"),
    ({"moon": "It starts."}, "not in the plan"),
])
def test_a_wrong_line_is_refused(change, says):
    draft = good()
    draft["launches"].update(change)
    assert says in note.problem(draft, FACTS)


def test_a_missing_launch_and_a_wrong_form_are_refused():
    draft = good()
    del draft["launches"]["employer"]
    assert "Employer benefit program" in note.problem(draft, FACTS)
    assert note.problem([], FACTS) and note.problem({"opening": 3}, FACTS)


def test_dates_totals_and_the_request_come_from_the_plan_whatever_the_model_adds():
    out = write(json.dumps({**good(), "opening": "This plan leaves 21,473 late and earns more.", "ask": "Approve 5 April."}))
    assert out["source"] == "model" and "earns more" not in out["text"] and "5 April" not in out["text"]
    assert "health plan, home delivery: 3 May instead of 5 Apr. The insurance claim connection" in out["text"]
    assert "leaves none late. It earns $464,140 less" in out["text"]


def test_a_list_that_makes_patients_wait_is_not_put_up_for_approval():
    text = note.rule_text(note.facts(S, TODAY, TODAY))
    assert "Please approve" not in text and "not ready to approve" in text
    assert "This plan" not in text  # there is only one list to talk about
    assert "54,890 more prescriptions are late" in text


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
    assert out["source"] == "rules" and "26 Apr" in out["reason"] and "3 May" in out["text"]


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
