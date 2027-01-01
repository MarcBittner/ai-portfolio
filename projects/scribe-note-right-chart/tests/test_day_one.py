"""The sample day, counted by hand from the schedule in sample.py, and the repair of it."""
import pytest

from rightchart import ehr, sample
from rightchart.engine import advise, load, replay, verdict
from rightchart.hl7 import Message
from rightchart.repair import handover, plan, send

DAY = load(*sample.FILES)
ONE = sample.DAY_ONE
FIXED = ONE.model_copy(update={"visit_field": "SCH-2/PV1-19", "clinician_field": "AIP-3", "no_pick": "only_one"})


def count(settings):
    return {k: v for k, v in replay(DAY, settings)["counts"].items() if v}


def test_day_one():
    r = replay(DAY, ONE)
    assert count(ONE) == {"right": 14, "wrong_patient": 3, "wrong_visit": 3, "held": 8}
    assert r["accepted"] == 20  # the EHR said AA to all six wrong ones
    assert sum(n["clinician"] == "P1002" and n["outcome"] == "held" for n in r["notes"]) == 6


def test_following_the_advice_reaches_a_go_in_three_changes():
    assert count(FIXED) == {"right": 24, "held": 4}
    assert verdict(replay(DAY, FIXED), 4)["go"]
    s, used = ONE, []
    while advice := advise(DAY, s)["advice"]:
        used.append(advice[0]["setting"])
        s = s.model_copy(update={advice[0]["setting"]: advice[0]["value"]})
        assert len(used) < 6
    assert s == FIXED and len(used) == 3
    for a in advise(DAY, ONE)["advice"]:
        assert a["wrong_after"] < a["wrong_before"]


def test_trade_offs_after_the_fix():
    narrow = replay(DAY, FIXED.model_copy(update={"window": 30}))
    assert narrow["counts"]["wrong_patient"] == 1
    assert count(FIXED.model_copy(update={"no_pick": "hold"})) == {"right": 23, "held": 5}
    assert not verdict(replay(DAY, FIXED.model_copy(update={"no_pick": "hold"})), 4)["go"]
    assert replay(DAY, FIXED.model_copy(update={"visit_field": "SCH-2"}))["counts"]["held"] == 5


def test_plan_cancels_first_and_leaves_signed_notes_to_people():
    p = plan(DAY, ONE)
    # 6 wrong, 1 of them signed: 5 cancels and 5 new filings, plus 8 held notes to file = 18 messages.
    assert [m["event"] for m in p["messages"]].count("T11") == 5
    assert len(p["messages"]) == 18 and len(p["by_hand"]) == 1
    ids = [m["id"] for m in p["messages"]]
    assert [m["event"] for m in p["messages"][:6]] == ["T11", "T02"] * 3  # the three in another patient's chart come first
    assert {m["note"] for m in p["messages"][:6]} == {"N03", "N08", "N24"}
    for m in p["messages"]:
        if m["after"]:
            assert ids.index(m["after"]) < ids.index(m["id"])


def test_lost_answer_then_carry_on_files_each_note_once():
    first = send(DAY, ONE, [], [], drop_at=4)
    assert first["stopped"] and first["counts"] == {"confirmed": 3, "unknown": 1, "waiting": 14, "refused": 0}
    assert len(first["delivered"]) == 4 and len(first["confirmed"]) == 3
    again = send(DAY, ONE, first["delivered"], first["confirmed"], drop_at=None)
    assert again["counts"]["confirmed"] == 18 and not again["stopped"]
    assert "already" in next(m for m in again["messages"] if m["id"] == first["delivered"][3])["ack"]
    assert again["charts"] == {"right": 27, "wrong": 1, "double": 0, "missing": 0}
    third = send(DAY, ONE, again["delivered"], again["confirmed"], drop_at=None)
    assert third["delivered"] == again["delivered"] and third["charts"] == again["charts"]


@pytest.mark.parametrize("at", range(1, 19))
def test_line_lost_at_any_message(at):
    a = send(DAY, ONE, [], [], drop_at=at)
    b = send(DAY, ONE, a["delivered"], a["confirmed"], drop_at=None)
    assert b["charts"] == {"right": 27, "wrong": 1, "double": 0, "missing": 0}


def test_made_up_message_ids_change_nothing():
    assert send(DAY, ONE, ["nope", "nope"], ["nope"], None)["charts"]["right"] == 27


def test_ehr_keeps_signed_notes():
    day = ehr.Ehr(DAY["visits"])
    row = next(n for n in replay(DAY, ONE)["notes"] if n["outcome"] == "wrong_visit" and n["signed"])
    day.receive(row["message"], signed=True)
    cancel = ehr.cancel_message("x", row["id"], "40031", "50311", row["ended"])
    code, text = day.receive(cancel)
    assert code == "AE" and "signed" in text


def test_note_text_survives_the_separators():
    text = "BP 128|82 & weight ^ up ~2 lb \\ recheck\nsecond line"
    m = Message(ehr.file_message("c", "N", "1", "2", "P^X", text, "20270111170000+0000"))
    assert m.get("OBX", 5) == text and m.get("PV1", 19) == "2"


def test_handover_counts_match_and_names_no_patient():
    sent = send(DAY, ONE, [], [], None)
    text = handover(DAY, ONE, FIXED, 4, sent["delivered"], sent["confirmed"])
    assert "3 notes were filed in another patient's chart" in text
    assert "SCH-2" in text and "AIP-3" in text
    for name in DAY["names"].values():
        assert name.split(",")[0] not in text
