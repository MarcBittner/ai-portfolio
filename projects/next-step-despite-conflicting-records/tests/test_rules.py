import copy
import json
from pathlib import Path

import pytest
from make_data import ROOT, SETS, build_set
from make_shown import build as build_shown
from score import score

from nextstep import SETTINGS
from nextstep.calls import call_key, usable
from nextstep.desk import Desk
from nextstep.engine import Book
from nextstep.exports import DATA, load
from nextstep.rules import STEPS, TABLE, decide, refused_mail

# Worked out by hand from the six firms' records: setting -> (step, person).
BY_HAND = {
    "Halvern Castings": [("call", "Tom Becker"), ("call", "Tom Becker"), ("call", "Priya Raman")],
    "Corbel Bottling": [("call", "Dana Ortiz")] * 3,
    "Tessary Foods": [("call", "Sam Okafor"), ("pass", None), ("pass", None)],
    "Ostrander Gear Works": [("call", "Lena Voss"), ("call", "Lena Voss"), ("ask", None)],
    "Lindqvist Packaging": [("answer", "Rosa Delgado")] * 3,
    "Marrow Plastics": [("ask", None)] * 3,
}


@pytest.mark.parametrize("firm", BY_HAND)
def test_each_setting_against_hand_worked_firms(desk, firm):
    got = [desk.propose(firm, s) for s in SETTINGS]
    assert [(p["step"], p["person"]) for p in got] == BY_HAND[firm]


def test_the_table_uses_seven_steps_and_no_more():
    assert {step for _, step, _ in TABLE} == set(STEPS) and len(STEPS) == 7


def test_a_list_loaded_today_beats_a_later_statement_only_when_the_newest_entry_wins(desk):
    latest = desk.claims("Halvern Castings", "latest")
    proven = desk.claims("Halvern Castings", "proven")
    top = {name: next(c for c in claims if c["fact"] == "contact" and c["rank"] == 1)
           for name, claims in (("latest", latest), ("proven", proven))}
    assert top["latest"]["source"] == "import" and top["latest"]["true_as_of"] == "2026-09-03"
    assert top["proven"]["system"] == "call" and top["proven"]["true_as_of"].startswith("2026-12-09")


def test_a_list_without_a_date_has_none(desk):
    claims = desk.claims("Corbel Bottling", "proven")
    (imported,) = [c for c in claims if c["source"] == "import"]
    assert imported["true_as_of"] is None and imported["proof"] == 5


def _one_call(line: str, speaker: str, kind: str):
    call = {"metaData": {"id": "1", "started": "2026-12-01T10:00:00Z"},
            "parties": [{"speakerId": "s0", "affiliation": "Internal"},
                        {"speakerId": "s1", "affiliation": "External"}]}
    transcript = [{"speakerId": speaker, "sentences": [{"text": line}]}]
    said = {"kind": kind, "speaker": speaker, "quote": line, "certain": True}
    return usable(said, call, transcript), call, transcript


def test_our_own_seller_is_no_proof():
    assert _one_call("So you are the one who decides.", "s0", "claims_other_decides")[0] is None
    assert _one_call("I make this decision.", "s1", "self_decides")[0] is not None


def test_a_changed_letter_loses_the_fact():
    _, call, transcript = _one_call("I make this decision.", "s1", "self_decides")
    said = {"kind": "self_decides", "speaker": "s1", "certain": True}
    assert usable({**said, "quote": "I make this decision."}, call, transcript)
    assert usable({**said, "quote": "I make this decisien."}, call, transcript) is None
    assert usable({**said, "quote": "I make this decision.", "speaker": "s0"}, call, transcript) is None


def test_a_changed_letter_in_the_export_loses_the_fact():
    data = load()
    halvern = build_shown()["gong"]
    assert data["gong"] == halvern
    changed = copy.deepcopy(data)
    call = changed["gong"]["calls"][0]
    transcript = changed["gong"]["callTranscripts"][0]["transcript"]
    reading = changed["readings"][call_key(call, transcript)]
    sentence = transcript[-1]["sentences"][0]
    sentence["text"] = sentence["text"].replace("over", "ovr")
    changed["readings"] = {call_key(call, transcript): reading}
    p = Desk(Book(changed)).propose("Halvern Castings", "proven")
    assert p["person"] == "Tom Becker"


def test_something_hedged_is_no_fact():
    call = {"parties": [{"speakerId": "s1", "affiliation": "External"}]}
    transcript = [{"speakerId": "s1", "sentences": [{"text": "I might move."}]}]
    assert usable({"kind": "hedge_moving", "speaker": "s1", "quote": "I might move.", "certain": False},
                  call, transcript) is None


@pytest.mark.parametrize("setting", SETTINGS)
def test_no_mail_ever_goes_to_somebody_who_said_no(set_a, setting):
    answers = json.loads((ROOT / "answers" / "set_a.json").read_text())
    claims = set_a.claims(setting)
    refused = 0
    for firm in (a["firm"] for a in answers):
        mine = [c for c in claims if c["firm_id"] == firm]
        d = decide(mine)
        no = refused_mail(mine)
        refused += len(no)
        assert not (d.step == "mail" and d.person in no), firm
    assert len(answers) == 120 and refused >= 9


def test_a_later_yes_from_the_same_person_allows_mail_again(set_a):
    answers = json.loads((ROOT / "answers" / "set_a.json").read_text())
    said_no = [a for a in answers if a["kind"] == "Said no to mail"]
    assert [a["step"] for a in said_no] == ["call"] * 9 + ["mail"] * 3
    decisions = set_a.decide_all("proven", [a["firm"] for a in said_no])
    assert [decisions[a["firm"]].step for a in said_no] == [a["step"] for a in said_no]


def test_the_counts_on_the_page_are_the_ones_a_run_gives():
    assert json.loads((DATA / "counts.json").read_text()) == score("b")


def test_the_sets_are_120_firms_with_48_planted_and_at_least_eight_of_each():
    for name in SETS:
        answers = build_set(name)[1]
        assert answers == json.loads((ROOT / "answers" / f"set_{name}.json").read_text())
        assert len(answers) == 120 and sum(1 for a in answers if a["planted"]) == 48
        assert all(sum(1 for a in answers if a["planted"] == kind) >= 8 for kind in "abcd")


def test_the_file_with_the_right_steps_is_read_by_no_code_of_the_app():
    package = Path(__file__).resolve().parents[1] / "src"
    for path in package.rglob("*"):
        if path.suffix in {".py", ".sql", ".js"}:
            text = path.read_text()
            assert not any(word in text for word in ("answers/", '"answers"', "set_a.json", "set_b.json")), path
    docker = (package.parent / "Dockerfile").read_text()
    assert "answers" not in docker and "tools" not in docker


def test_the_hand_worked_file_agrees_with_the_best_proven_rule_where_it_is_sure(desk):
    for row in json.loads((ROOT / "answers" / "shown.json").read_text()):
        p = desk.propose(row["firm"], "proven")
        assert (p["step"], p["person"]) == (row["step"], row["person"]) or p["step"] == "ask"
