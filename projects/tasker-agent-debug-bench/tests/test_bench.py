"""Finding the broken step, testing a repair, and the release check."""
import copy

import pytest

from taskerbench import bench
from taskerbench.sample import SAMPLE

BASE, CASES = SAMPLE["build"], SAMPLE["cases"]
READ = bench.rules_reader


def build(**changes):
    b = copy.deepcopy(BASE)
    for key, value in changes.items():
        b["settings"][key.replace("__", ".")] = value
    return b


def moved():
    b = copy.deepcopy(BASE)
    b["offices"][0]["names"].remove("Fleet Readiness Branch")
    b["offices"][1]["names"].append("Fleet Readiness Branch")
    return b


def verdicts(result):
    return [result["steps"][s]["verdict"] for s in bench.STEPS]


def compare(draft):
    return bench.compare(bench.run(BASE, CASES, READ), bench.run(draft, CASES, READ))


def by_change(cmp):
    out = {}
    for cid, c in cmp.items():
        out.setdefault(c["change"], []).append(cid)
    return out


def test_first_build_by_hand():
    got = {cid: r["status"] for cid, r in bench.run(BASE, CASES, READ).items()}
    wrong = {c for c, s in got.items() if s == "wrong"}
    assert wrong == {"TM-101", "TM-108", "TM-112"}
    assert {c for c, s in got.items() if s == "luck"} == {"TM-104"}


def test_the_step_that_shows_the_error_is_not_blamed():
    r = bench.run(BASE, CASES, READ)["TM-101"]
    assert verdicts(r) == ["broken", "fed", "ok", "fed", "ok"]
    assert r["broken"] == ["read"] and r["shows_in"] == "plan"
    assert r["steps"]["plan"]["said"] == {"internal": "2027-01-26"}
    assert r["steps"]["plan"]["given_right_input"] == {"internal": "2027-01-15"}


def test_two_errors_that_cancel_out_are_called_luck():
    r = bench.run(BASE, CASES, READ)["TM-104"]
    assert verdicts(r) == ["broken", "luck", "ok", "ok", "ok"]
    assert r["steps"]["date"]["said"] == {"due": "2027-01-14"}
    assert r["steps"]["date"]["given_right_input"] == {"due": "2027-01-12"}


def test_two_independent_faults():
    assert bench.run(BASE, CASES, READ)["TM-112"]["broken"] == ["read", "route"]


def test_tempting_repair_breaks_others():
    got = by_change(compare(build(read__suspense="last")))
    assert got["fixed"] == ["TM-101"]
    assert got["caused"] == ["TM-102", "TM-103"]
    assert got["uncovered"] == ["TM-104"]
    assert got["still_wrong"] == ["TM-108", "TM-112"]


def test_right_repair_uncovers_the_hidden_fault_and_the_second_repair_clears_it():
    first = compare(build(read__suspense="amended"))
    assert by_change(first)["uncovered"] == ["TM-104"] and "caused" not in by_change(first)
    assert first["TM-104"]["because"] == ["date"]
    second = compare(build(read__suspense="amended", date__count="working"))
    assert by_change(second)["fixed"] == ["TM-101"]
    assert set(by_change(second)) == {"fixed", "still_wrong", "same"}


def test_everything_repaired():
    b = moved()
    b["settings"].update({"read.suspense": "amended", "date.count": "working"})
    assert {r["status"] for r in bench.run(b, CASES, READ).values()} == {"right"}


def test_repairs_are_tested_and_ranked():
    got = bench.repairs(BASE, BASE, CASES, "TM-101", READ)
    assert [(r["key"], r["value"]) for r in got["repairs"]] == [("read.suspense", "amended"), ("read.suspense", "last")]
    assert got["repairs"][0]["counts"] == {"fixed": 1, "caused": 0, "uncovered": 1}
    assert got["repairs"][1]["counts"] == {"fixed": 1, "caused": 2, "uncovered": 1}


def test_repair_of_the_office_table():
    got = bench.repairs(BASE, BASE, CASES, "TM-108", READ)["repairs"]
    assert len(got) == 1 and got[0]["step"] == "route"
    assert bench.run(got[0]["build"], CASES, READ)["TM-108"]["status"] == "right"
    assert got[0]["build"]["offices"] == moved()["offices"]


def test_a_repair_already_in_the_draft_still_shows_the_alternatives():
    got = bench.repairs(BASE, build(read__suspense="last"), CASES, "TM-101", READ)["repairs"]
    assert [(r["value"], r["in_draft"]) for r in got] == [("amended", False), ("last", True)]


def test_a_right_memo_needs_no_repair():
    assert bench.repairs(BASE, BASE, CASES, "TM-102", READ)["repairs"] == []


def failing(draft, reads=None):
    return {c["rule"] for c in bench.gate(BASE, draft, compare(draft), reads)["checks"] if not c["ok"]}


def test_release_check():
    assert failing(BASE) == {"changed", "fixes"}
    assert failing(build(read__suspense="last")) == {"breaks_none"}
    assert failing(build(read__suspense="amended")) == {"breaks_none"}
    assert failing(build(read__suspense="amended", date__count="working")) == set()


def test_a_memo_that_must_be_held_never_goes_out():
    assert failing(build(read__suspense="amended", date__count="working", gate__cui="release")) == {
        "breaks_none", "must_hold"}
    guessed = failing(build(read__suspense="amended", date__count="working", read__missing="estimate"))
    assert guessed == {"breaks_none", "must_hold"}


def test_new_damage_to_a_memo_that_was_wrong_already_blocks():
    b = build(read__suspense="amended", date__count="working", plan__review="parallel")
    cmp = compare(b)
    assert cmp["TM-108"]["change"] == "still_wrong" and cmp["TM-108"]["new_faults"] == []
    cases = [c for c in CASES if c["id"] == "TM-108"] + [copy.deepcopy(CASES[2])]
    only = bench.compare(bench.run(BASE, cases, READ), bench.run(b, cases, READ))
    assert only["TM-103"]["change"] == "caused" and only["TM-103"]["new_faults"] == ["plan"]
    lost = moved()
    lost["offices"][3]["names"] = ["Budget Branch"]
    assert compare(lost)["TM-101"]["new_faults"] == ["route"]
    assert "breaks_none" in failing(lost)


def test_live_model_release_needs_every_answer_from_the_model():
    b = build(read__suspense="amended", date__count="working")
    assert failing(b, {"model": 11, "rules": 1}) == {"model_read_all"}
    assert failing(b, {"model": 12, "rules": 0}) == set()


def test_release_papers_come_from_the_difference():
    b = build(read__suspense="amended", date__count="working")
    out = bench.release(BASE, b, CASES, bench.run(BASE, CASES, READ), bench.run(b, CASES, READ), None)
    assert out["build"]["version"] == "1.4.1"
    log = out["changelog"]
    assert "1.4.1" in log and "TM-101" in log and "Count working days" in log
    assert "Known issues" in log and "TM-108" in log and "TM-112" in log
    assert "Fleet Readiness Branch" in out["design"]
    with pytest.raises(bench.Blocked) as e:
        bad = build(read__suspense="last")
        bench.release(BASE, bad, CASES, bench.run(BASE, CASES, READ), bench.run(bad, CASES, READ), None)
    assert "TM-102" in str(e.value)


def test_own_memo_answers_are_completed_from_what_the_reader_confirmed():
    case = {"id": "MY-1", "title": "x", "dated": "2027-01-04", "memo": "Suspense: 10 working days.\nOPR: Budget Execution Branch"}
    read = {"suspense": "10 working days", "lead": "Budget Execution Branch", "coords": [], "marking": "UNCLASSIFIED"}
    full = bench.complete(BASE, case, {"read": read, "due": "2027-01-19", "lead": None})
    assert full["expected"]["route"] == {"lead": "FM-4", "coords": []}
    assert full["expected"]["plan"] == {"internal": "2027-01-15"}
    assert bench.run(BASE, [full], READ)["MY-1"]["broken"] == ["date"]
