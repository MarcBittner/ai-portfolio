"""The rules, on small sessions worked out by hand. The voice result is given, so no sound is needed."""
import copy

import pytest

from swapgate import gate


def turn(speaker, text, code=None, at=0):
    return dict(start=float(at), end=at + 2.0, speaker=speaker, text=text, code=code)


def voices(pattern, separation=12.0):
    """'ABA?' : clear voices A and B, '?' too short, '3' neither, '&' both."""
    why = {"?": "short", "3": "neither", "&": "both"}
    turns = [dict(voice="AB".index(c) if c in "AB" else None, margin=80.0 if c in "AB" else 0.0,
                  why=why.get(c, "clear"), split=None, hz=100, speech=1.5) for c in pattern]
    return dict(separation=separation, hz=[95, 220], turns=turns)


TALK = [
    ("clinician", "How has the week been for you?", None),
    ("participant", "I went to work and my evenings were bad.", None),
    ("clinician", "Do you sleep?", None),
    ("participant", "I wake at three.", None),
    # The diarizer swaps the two people from here on.
    ("participant", "So some nights it feels easier not to wake up.", "ideation"),
    ("clinician", "Yes. Most nights.", None),
    ("participant", "Let us call your sister together.", "plan"),
]


def session(rows=TALK, **more):
    turns = [turn(s, t, c, at=i * 3) for i, (s, t, c) in enumerate(rows)]
    return dict(dict(id="X", split="train", participant="P-1", clinician="K-1", kind="Therapy session", turns=turns),
                **more)


def test_a_swap_partway_is_found_and_each_turn_is_named():
    found = gate.assess(session(), voices("ABABABA"))
    assert found["clinician_voice"] == 0
    assert [t["finding"] for t in found["turns"]] == ["agrees"] * 4 + ["swapped"] * 3
    assert found["problems"] == ["swap"]


def test_what_happens_to_the_codes_after_the_speaker_is_put_right():
    s = session()
    rows, queue = gate.rework(s, gate.assess(s, voices("ABABABA")), "repair", {})
    # Row 5: the code was for the participant, the clinician said it. Void.
    # Row 6: no code, but nobody looked at it as the participant's words. Not a negative, and next to a fallen code.
    # Row 7: the code fits either person, but was given to the wrong one. Confirm.
    assert [(q["row"], q["ask"]) for q in queue] == [("X:5", "void"), ("X:6", "beside"), ("X:7", "confirm")]
    assert [r["row"] for r in rows if r["state"] == "in"] == ["X:1", "X:2", "X:3", "X:4"]
    assert all(r["code"] is None for r in rows if r["state"] == "held")


def test_an_answer_brings_the_row_back_with_the_right_speaker():
    s = session()
    rows, queue = gate.rework(s, gate.assess(s, voices("ABABABA")), "repair",
                              {"X:6": dict(role="participant", code="ideation")})
    row = next(r for r in rows if r["row"] == "X:6")
    assert (row["state"], row["speaker"], row["code"], row["judged"]) == ("in", "participant", "ideation", "again")
    assert "X:6" not in [q["row"] for q in queue]


def test_a_code_that_does_not_belong_to_the_speaker_is_refused():
    s = session()
    with pytest.raises(gate.Refused, match="Suicidal ideation, disclosed"):
        gate.rework(s, gate.assess(s, voices("ABABABA")), "repair", {"X:5": dict(role="clinician", code="ideation")})


def test_a_code_that_already_fits_the_right_speaker_is_kept():
    rows = [list(r) for r in TALK]
    rows[5][2] = "ideation"  # shown as the clinician, coded as the participant's words all the same
    s = session(rows)
    out, queue = gate.rework(s, gate.assess(s, voices("ABABABA")), "repair", {})
    assert next(r for r in out if r["row"] == "X:6")["state"] == "in"
    assert "X:6" not in [q["row"] for q in queue]


def test_a_session_reversed_from_the_first_turn_waits_for_a_person():
    flip = {"clinician": "participant", "participant": "clinician"}
    s = session([(flip[a] if i < 4 else a, b, c) for i, (a, b, c) in enumerate(TALK)])
    v = voices("ABABABA")
    found = gate.assess(s, v)
    assert found["problems"] == ["reversed"] and found["clinician_voice"] is None and found["words_say"] == 0
    rows, queue = gate.rework(s, found, "repair", {})
    assert {r["state"] for r in rows} == {"held"} and queue == []
    settled = gate.assess(s, v, "A")
    assert [t["finding"] for t in settled["turns"]] == ["swapped"] * 7
    kept = gate.assess(s, v, "B")
    assert [t["finding"] for t in kept["turns"]] == ["agrees"] * 7


def test_voices_that_are_too_close_are_never_used_to_change_a_speaker():
    s = session()
    found = gate.assess(s, voices("ABABABA", separation=2.6))
    assert found["problems"] == ["close"] and {t["finding"] for t in found["turns"]} == {"unknown"}
    assert {r["state"] for r in gate.rework(s, found, "repair", {})[0]} == {"held"}
    heard = gate.assess(s, voices("ABABABA", separation=2.6), "labels")
    assert {r["state"] for r in gate.rework(s, heard, "repair", {})[0]} == {"in"}


def test_a_short_turn_is_trusted_beside_good_turns_and_asked_about_beside_swapped_ones():
    quiet = gate.assess(session(), voices("AB?BBAB"))
    assert quiet["turns"][2]["finding"] == "agrees"
    beside = gate.assess(session(), voices("ABABA?A"))
    assert beside["turns"][5]["finding"] == "short"
    assert ("X:6", "speaker") in [(q["row"], q["ask"]) for q in gate.rework(session(), beside, "repair", {})[1]]


def test_a_third_person_is_held_and_leaves_when_named():
    s = session(TALK[:4])
    found = gate.assess(s, voices("AB3B"))
    rows, queue = gate.rework(s, found, "repair", {})
    assert [(q["row"], q["ask"]) for q in queue] == [("X:3", "speaker")]
    rows, _ = gate.rework(s, found, "repair", {"X:3": dict(role="someone else", code=None)})
    assert rows[2]["state"] == "out"


def test_two_people_in_one_turn_become_two_rows_split_at_a_sentence():
    s = session([*TALK[:4], ("clinician", "What came first? My chest gets tight.", "reflection")])
    v = voices("ABAB&")
    v["turns"][4].update(split=12.9, sides=[0, 1])
    rows, queue = gate.rework(s, gate.assess(s, v), "repair", {})
    a, b = rows[-2:]
    assert (a["row"], a["speaker"], a["text"], a["end"]) == ("X:5a", "clinician", "What came first?", 12.9)
    assert (b["row"], b["speaker"], b["text"], b["start"]) == ("X:5b", "participant", "My chest gets tight.", 12.9)
    assert {a["state"], b["state"]} == {"held"} and [q["ask"] for q in queue] == ["split", "split"]


def world(floor=1, **decisions):
    clean = session(TALK[:4], id="Y", participant="P-2")
    s = session()
    pairs = [(s, gate.assess(s, voices("ABABABA"))), (clean, gate.assess(clean, voices("ABAB")))]
    return pairs, dict(floor=floor, minutes=1.0, decisions=decisions, answers={})


def test_the_cut_is_refused_while_a_wrong_speaker_is_left_in():
    pairs, state = world(floor=0)
    out = gate.cut(pairs, state)
    assert out["version"] is None and out["blockers"][0]["kind"] == "speakers" and "X" in out["blockers"][0]["text"]


def test_the_cut_is_refused_when_a_rare_code_falls_under_the_floor_and_answers_lift_it():
    pairs, state = world(floor=1, X="repair")
    out = gate.cut(pairs, state)
    short = [b for b in out["blockers"] if b["kind"] == "floor"]
    assert [b["code"] for b in short] == ["ideation", "plan"]
    assert out["version"] is None
    state["answers"] = {"X:6": dict(role="participant", code="ideation"), "X:7": dict(role="clinician", code="plan")}
    out = gate.cut(pairs, state)
    assert out["blockers"] == [] and out["version"]["id"]
    ids = [r["row"] for r in out["version"]["rows"]]
    assert "X:5" not in ids and "X:6" in ids
    assert [h["row"] for h in out["version"]["held"]] == ["X:5"]


def test_leaving_the_session_out_also_loses_the_rare_code():
    pairs, state = world(floor=1, X="drop")
    assert "ideation" in [b.get("code") for b in gate.cut(pairs, state)["blockers"]]
    state["floor"] = 0
    assert {r["session"] for r in gate.cut(pairs, state)["version"]["rows"]} == {"Y"}


def test_the_version_name_depends_on_the_content_and_not_on_the_order():
    pairs, state = world(floor=0, X="repair")
    first = gate.cut(pairs, state)["version"]
    assert gate.cut(pairs[::-1], copy.deepcopy(state))["version"]["id"] == first["id"]
    state["answers"] = {"X:6": dict(role="participant", code=None)}
    assert gate.cut(pairs, state)["version"]["id"] != first["id"]


def test_one_participant_in_two_splits_stops_the_cut():
    pairs, state = world(floor=0, X="repair")
    pairs[1][0].update(split="test", participant="P-1")
    assert "split" in [b["kind"] for b in gate.cut(pairs, state)["blockers"]]


def test_a_changed_test_split_is_reported():
    pairs, state = world(floor=0, X="repair")
    assert gate.cut(pairs, state)["version"]["test_changed"] == []
    pairs[0][0]["split"] = "test"
    assert gate.cut(pairs, state)["version"]["test_changed"] == ["X"]


def test_three_ways_out_are_priced():
    s = session()
    ways = {w["way"]: w for w in gate.ways_out(s, gate.assess(s, voices("ABABABA")), 1.5)}
    assert (ways["repair"]["turns"], ways["repair"]["ask"], ways["repair"]["minutes"]) == (7, 3, 4.5)
    assert (ways["drop"]["turns"], ways["drop"]["minutes"]) == (0, 0)
    assert (ways["again"]["turns"], ways["again"]["minutes"]) == (7, 10.5)


def test_the_refusal_accounts_for_every_example_the_old_version_showed():
    pairs, state = world(floor=1, X="repair")
    texts = {b["code"]: b["text"] for b in gate.cut(pairs, state)["blockers"]}
    assert "showed 1: 1 was on the wrong person." in texts["ideation"]
    assert "showed 1: 1 is held back until somebody judges it." in texts["plan"]


def test_rows_add_up_when_one_turn_becomes_two():
    s = session([*TALK[:4], ("clinician", "What came first? My chest gets tight.", None)])
    v = voices("ABAB&")
    v["turns"][4].update(split=12.9, sides=[0, 1])
    d = gate.cut([(s, gate.assess(s, v))], dict(floor=0, minutes=1, decisions={"X": "repair"}, answers={}))["diff"]
    assert d["before"] + d["extra"] == d["after"] + d["held"] + d["out"] == 6 and d["extra"] == 1


def test_test_rows_that_wait_are_counted():
    pairs, state = world(floor=0, X="repair")
    pairs[0][0]["split"] = "test"
    assert gate.cut(pairs, state)["version"]["test_waiting"] == 3


def test_before_a_repair_nothing_is_split_and_wrong_rows_are_named():
    s = session([*TALK, ("clinician", "What came first? My chest gets tight.", None)])
    v = voices("ABABABA&")
    v["turns"][7].update(split=22.0, sides=[0, 1])
    for way in (None, "drop"):
        state = dict(floor=0, minutes=1, decisions={"X": way} if way else {}, answers={})
        d = gate.cut([(s, gate.assess(s, v))], state)["diff"]
        assert (d["before"], d["extra"]) == (8, 0)
        assert d["after"] + d["held"] + d["out"] + d["wrong"] == 8 and d["wrong"] == (0 if way else 3)
