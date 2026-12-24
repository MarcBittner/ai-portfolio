import copy

import pytest

from falsepass import sample
from falsepass.assist import strengthen
from falsepass.defect import report
from falsepass.judge import judge
from falsepass.workspace import load

EXPECTED = {  # worked out by hand from the sample scripts: verdict, broken systems caught, broken systems tried
    "SYS-101": ("weak", 0, 3),
    "SYS-102": ("weak", 2, 5),
    "SYS-103": ("good", 4, 4),
    "SYS-201": ("weak", 1, 6),  # it looks at 50 and 250 ms, so a limit of 200 slips through too
    "SYS-202": ("weak", 2, 6),
    "SYS-203": ("no_test", 0, 6),
    "SYS-301": ("too_strict", 0, 4),
}


def row(result, rid):
    return next(r for r in result["requirements"] if r["id"] == rid)


def verdicts(ws):
    return {r["id"]: r["verdict"] for r in judge(ws)["requirements"]}


def put(ws, change):
    for t in ws["tests"]:
        if t["id"] == change["test"]["id"]:
            t["script"] = change["test"]["script"]
            return
    ws["tests"].append(change["test"])


def strengthen_all(ws):
    for r in ws["requirements"]:
        put(ws, strengthen(ws, r["id"]))


def test_all_green_but_one_requirement_has_good_evidence():
    result = judge(sample.workspace())
    assert result["summary"]["passing"] == result["summary"]["tests"] == 6
    assert {r["id"]: (r["verdict"], r["caught"], r["tried"]) for r in result["requirements"]} == EXPECTED
    assert result["summary"]["good"] == 1


def test_which_broken_systems_the_age_test_misses():
    t = next(t for t in judge(sample.workspace())["tests"] if t["requirement"] == "SYS-201")
    assert [f["name"] for f in t["broken"] if not f["caught"]] == [
        "Invalid 1 ms too early", "Invalid 1 ms too late", "Valid for twice as long", "Reading resets the age",
        "Checks the age once per frame"]


def test_strengthening_uncovers_the_defects_the_green_run_hid():
    ws = sample.workspace()
    strengthen_all(ws)
    assert verdicts(ws) == {"SYS-101": "good", "SYS-102": "defect", "SYS-103": "good", "SYS-201": "defect",
                            "SYS-202": "good", "SYS-203": "defect", "SYS-301": "good"}
    ws["build"] = "4.2.1"
    assert verdicts(ws) == {**dict.fromkeys(EXPECTED, "good"), "SYS-202": "defect"}
    ws["build"] = "4.2.2"
    assert set(verdicts(ws).values()) == {"good"}


def test_strengthen_changes_nothing_when_nothing_is_missing():
    ws = sample.workspace()
    before = next(t for t in ws["tests"] if t["requirement"] == "SYS-103")["script"]
    change = strengthen(ws, "SYS-103")
    assert change["test"]["script"] == before and change["added"] == [] and change["removed"] == []


def test_strengthen_removes_the_assert_that_rejects_a_correct_system():
    ws = sample.workspace()
    change = strengthen(ws, "SYS-301")
    assert len(change["removed"]) == 1 and "260" in change["removed"][0]
    assert "assert bench.takeover_ms() == 260" not in [x.strip() for x in change["test"]["script"].splitlines()]


def test_changed_requirement_makes_a_good_test_wrong_and_the_build_late():
    ws = sample.workspace()
    put(ws, strengthen(ws, "SYS-201"))
    ws["build"] = "4.2.2"
    assert verdicts(ws)["SYS-201"] == "good"
    req = next(r for r in ws["requirements"] if r["id"] == "SYS-201")
    req["text"] = req["text"].replace("100 ms", "80 ms")
    assert verdicts(ws)["SYS-201"] == "too_strict"  # it still demands VALID at 100 ms
    put(ws, strengthen(ws, "SYS-201"))
    assert verdicts(ws)["SYS-201"] == "defect"  # the build still waits 100 ms


def test_dropping_the_word_consecutive_turns_the_rule_round():
    ws = sample.workspace()
    put(ws, strengthen(ws, "SYS-102"))
    assert verdicts(ws)["SYS-102"] == "defect"
    req = next(r for r in ws["requirements"] if r["id"] == "SYS-102")
    req["text"] = req["text"].replace("consecutive ", "")
    assert verdicts(ws)["SYS-102"] == "too_strict"
    put(ws, strengthen(ws, "SYS-102"))
    assert verdicts(ws)["SYS-102"] == "good"  # counting every miss is now what the text asks for


def test_two_tests_share_the_proof():
    ws = sample.workspace()
    ws["requirements"] = [r for r in ws["requirements"] if r["id"] == "SYS-103"]
    ws["tests"] = [
        {"id": "A", "requirement": "SYS-103", "title": "a",
         "script": "bench.restart('MAINT')\nassert bench.restarts('MAINT') == 1"},
        {"id": "B", "requirement": "SYS-103", "title": "b",
         "script": "bench.restart('MAINT')\nbench.wait(60)\nassert bench.state('MAINT') == 'RUNNING'"}]
    assert [t["verdict"] for t in judge(ws)["tests"]] == ["weak", "weak"]
    assert verdicts(ws) == {"SYS-103": "good"}


def test_own_requirement_on_a_port_no_build_has():
    ws = sample.workspace()
    text = "GPS data shall be marked INVALID when it is older than 500 ms."
    ws["requirements"].append({"id": "SYS-900", "text": text})
    put(ws, strengthen(ws, "SYS-900"))
    r = row(judge(ws), "SYS-900")
    assert (r["verdict"], r["caught"], r["tried"]) == ("not_in_build", 6, 6)


def test_unclear_requirement_and_broken_script_do_not_stop_the_others():
    ws = sample.workspace()
    ws["requirements"][0]["text"] = "The scheduler shall recover quickly after an overrun."
    ws["tests"][1]["script"] = "import os"
    v = verdicts(ws)
    assert (v["SYS-101"], v["SYS-102"], v["SYS-103"]) == ("unclear", "script_error", "good")


def test_a_test_without_an_assert_catches_nothing():
    ws = sample.workspace()
    ws["tests"][2]["script"] = "bench.restart('MAINT')"
    r = row(judge(ws), "SYS-103")
    assert (r["verdict"], r["caught"]) == ("weak", 0)


def test_defect_report_gives_the_shortest_steps_that_still_fail():
    ws = sample.workspace()
    put(ws, strengthen(ws, "SYS-201"))
    tid = next(t["id"] for t in ws["tests"] if t["requirement"] == "SYS-201")
    r = report(ws, tid)
    steps = [s for s in r["steps"].splitlines() if s.strip().startswith(("bench", "assert"))]
    assert len(steps) == 3  # write, wait, read
    assert "4.2.0" in r["markdown"] and "SYS-201" in r["markdown"]
    ws["tests"] = [{"id": tid, "requirement": "SYS-201", "title": "x", "script": r["steps"]}]
    assert verdicts(ws)["SYS-201"] == "defect"


def test_no_defect_report_for_a_test_that_is_itself_wrong():
    ws = sample.workspace()
    ws["build"] = "4.2.2"
    t = next(t for t in ws["tests"] if t["requirement"] == "SYS-301")
    t["script"] = t["script"].replace("260", "270")
    result = judge(ws)
    assert next(x for x in result["tests"] if x["id"] == t["id"])["build"]["result"] == "fail"
    assert row(result, "SYS-301")["verdict"] == "too_strict"
    with pytest.raises(ValueError, match="test"):
        report(ws, t["id"])


def test_evidence_id_changes_with_text_script_and_build():
    ws = sample.workspace()
    seen = {judge(ws)["tests"][0]["evidence"]}
    for change in (lambda w: w.update(build="4.2.1"),
                   lambda w: w["requirements"][0].update(text=w["requirements"][0]["text"].replace("2 ms", "3 ms")),
                   lambda w: w["tests"][0].update(script=w["tests"][0]["script"] + "\n    bench.wait(1)\n")):
        other = copy.deepcopy(ws)
        change(other)
        seen.add(judge(other)["tests"][0]["evidence"])
    assert len(seen) == 4


@pytest.mark.parametrize("text", [
    "ATTITUDE data shall be marked INVALID when it is older than 1 ms.",
    "ATTITUDE data shall be marked INVALID when it is 2 ms old or older.",
    "ATTITUDE data shall be marked INVALID when it is older than 5000 ms.",
    "ATTITUDE data shall be marked INVALID when it is older than 39 ms.",
    "When a partition overruns its window, the next partition shall start no more than 1 ms late.",
    "When a partition overruns its window, the next partition shall start no more than 5 ms late.",
    "The health monitor shall restart a partition after 2 consecutive missed deadlines.",
    "The health monitor shall restart a partition after 50 missed deadlines and shall not restart any other partition.",
    "A partition that is commanded to restart shall be running again within 1 ms.",
    "A partition that is commanded to restart shall be running again within 5000 ms.",
    "The COMMAND queue shall hold 2 messages and shall refuse a further message with FULL.",
    "The COMMAND queue shall hold 200 messages, shall refuse more, and shall deliver them in the order sent.",
    "The standby channel shall take control between 2 ms and 3 ms after the last heartbeat.",
    "The standby channel shall take control between 4000 ms and 5000 ms after the last heartbeat.",
])
def test_written_checks_are_complete_at_the_ends_of_every_range(text):
    ws = {"build": "4.2.2", "requirements": [{"id": "R", "text": text}], "tests": []}
    change = strengthen(ws, "R")
    ws["tests"] = [change["test"]]
    t = judge(ws)["tests"][0]
    assert all(c["result"] == "pass" for c in t["conforming"])
    assert all(b["caught"] for b in t["broken"]) and t["broken"]


def test_arithmetic_on_a_takeover_that_never_came_is_a_failed_test():
    ws = sample.workspace()
    ws["tests"][5]["script"] = "bench.stop_heartbeat()\nbench.wait(400)\nassert bench.takeover_ms() - 250 <= 50"
    t = judge(ws)["tests"][5]
    assert next(b for b in t["broken"] if b["name"] == "Never takes control")["caught"]


def test_strengthen_keeps_the_indentation_of_the_script():
    for tid in ("TC-201", "TC-301"):
        ws = sample.workspace()
        t = next(t for t in ws["tests"] if t["id"] == tid)
        t["script"] = t["script"].replace("    ", "\t")
        put(ws, strengthen(ws, t["requirement"]))
        assert verdicts(ws)[t["requirement"]] in ("good", "defect")


def test_a_written_test_can_be_run_whatever_the_id_of_its_requirement():
    ws = sample.workspace()
    rid = "9" * 40
    ws["requirements"].append({"id": rid, "text": "GPS data shall be marked INVALID when it is older than 10 ms."})
    put(ws, strengthen(ws, rid))
    assert row(judge(load(ws)), rid)["verdict"] == "not_in_build"


def test_a_script_that_would_grow_too_long_is_not_changed():
    ws = sample.workspace()
    ws["tests"][3]["script"] += "#" * (7990 - len(ws["tests"][3]["script"]))
    with pytest.raises(ValueError, match="8,000"):
        strengthen(ws, "SYS-201")


def test_a_script_error_keeps_its_capitals():
    ws = sample.workspace()
    ws["tests"][0]["script"] = "import os"
    assert "supported. A script holds" in judge(ws)["tests"][0]["reason"]
