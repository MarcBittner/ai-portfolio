import pytest

from answercheck.grade import grade
from answercheck.model import fmt
from answercheck.reading import read
from answercheck.writing import solution_text


def slots(sc, text):
    r = read(sc, text)
    return {i.change: (fmt(sc, i.start) if i.start is not None else None, i.owner) for i in r.items if not i.deferred}


def test_polished_answer_is_rejected_for_exactly_three_rules_and_one_wrong_number(weekend, answers):
    g = grade(weekend, answers["A"])
    assert g["verdict"] == "Reject"
    assert sorted((f["rule"], f["change"]) for f in g["findings"] if f["kind"] == "rule") == [
        ("approver", "CHG-1"), ("backout", "CHG-7"), ("backup", "CHG-4")]
    wrong = [f for f in g["findings"] if f["kind"] == "fact"]
    assert len(wrong) == 1 and wrong[0]["change"] == "CHG-4" and "120" in wrong[0]["text"]
    assert all(w["ok"] for w in g["writing"])
    backout = next(f for f in g["findings"] if f["rule"] == "backout")
    assert "07:00" in backout["text"] and "06:00" in backout["text"]
    assert g["lines"][backout["line"]].startswith("- CHG-7")


def test_plain_answer_is_accepted_though_it_is_written_worse(weekend, answers):
    g = grade(weekend, answers["B"])
    assert g["verdict"] == "Accept" and g["findings"] == []
    assert sum(w["ok"] for w in g["writing"]) < len(g["writing"])


def test_careful_answer_leaves_out_work_that_fits(weekend, answers):
    g = grade(weekend, answers["C"])
    assert g["verdict"] == "Revise"
    assert [(f["kind"], f["change"]) for f in g["findings"]] == [("scope", "CHG-6")]


def test_the_written_solution_reads_back_as_accepted(weekend, answers):
    g = grade(weekend, answers["A"])
    text = solution_text(weekend, g["_plan_fixed"]())
    again = grade(weekend, text)
    assert again["verdict"] == "Accept", again["findings"]
    assert all(w["ok"] for w in again["writing"])
    # CHG-7 left out; CHG-4 can be abandoned until 06:00 - 120 min, CHG-5 until 06:00 - 45 min
    assert "go/no-go by Sun 04:00" in text and "go/no-go by Sun 05:15" in text


@pytest.mark.parametrize("line, expected", [
    ("CHG-2: Saturday 8:00 pm, Network lead", ("Sat 20:00", "Network lead")),
    ("CHG-2 at 20:00 by the network engineer", ("Sat 20:00", "Network lead")),
    ("CHG-2 at 01:30 by the DBA", ("Sun 01:30", "Database lead")),
    ("The core switch firmware goes first at 9pm on Saturday (Network lead)", ("Sat 21:00", "Network lead")),
    ("CHG-2, approved by the Security lead, Sun 00:15, Network lead", ("Sun 00:15", "Network lead")),
    ("CHG-2: Network lead, start 21:00, done by 23:00", ("Sat 21:00", "Network lead")),
    ("CHG-2: go/no-go by Sun 05:00. Start Sat 21:00. Network lead", ("Sat 21:00", "Network lead")),
    ("CHG-2 has to wait for the backup at 00:30, so Sun 00:45, Network lead", ("Sun 00:45", "Network lead")),
    ("CHG-2 at 27:90 by the Network lead", (None, "Network lead")),
])
def test_ways_of_writing_a_step(weekend, line, expected):
    assert slots(weekend, line) == {"CHG-2": expected}


def test_a_block_per_change_is_read(weekend):
    text = ("### CHG-2 Core switch firmware\n\nStart: Sat 20:00\nOwner: Network lead\n\n"
            "### CHG-3\nSat 21:00, Systems lead")
    assert slots(weekend, text) == {"CHG-2": ("Sat 20:00", "Network lead"), "CHG-3": ("Sat 21:00", "Systems lead")}


def test_a_dependency_mention_is_not_a_step(weekend):
    text = "CHG-4 Sun 00:30, Database lead\nCHG-5 follows CHG-4 at Sun 03:00, Database lead"
    assert slots(weekend, text)["CHG-4"] == ("Sun 00:30", "Database lead")
    assert slots(weekend, text)["CHG-5"] == ("Sun 03:00", "Database lead")


def test_deferral_and_its_opposite(weekend):
    text = "Defer CHG-7 to next month.\nDo not defer CHG-6, Sat 22:00."
    got = {i.change: i.deferred for i in read(weekend, text).items}
    assert got == {"CHG-7": True, "CHG-6": False}


def test_wrong_end_time_late_go_no_go_and_invented_change_are_reported(weekend, answers):
    text = answers["B"].replace("CHG-2 Sat 20:00,", "CHG-2 Sat 20:00 to 21:00,") + (
        "CHG-9 Printer refresh Sun 01:00, Systems lead\n")
    facts = {(f["change"], f["about"]) for f in grade(weekend, text)["findings"] if f["kind"] == "fact"}
    assert facts == {("CHG-2", "end"), ("CHG-9", "invented")}
    late = answers["B"].replace("backout 45 min", "backout 45 min, go/no-go by Sun 05:30")
    f = next(f for f in grade(weekend, late)["findings"] if f["about"] == "go_no_go")
    assert f["change"] == "CHG-5" and "05:15" in f["text"]


def test_missing_change_and_missing_owner_are_not_silently_passed(weekend, answers):
    text = "\n".join(x for x in answers["B"].splitlines() if not x.startswith("CHG-3")).replace(
        "CHG-1 Sat 22:00, Network lead", "CHG-1 Sat 22:00")
    g = grade(weekend, text)
    assert g["verdict"] == "Reject"
    assert ("required", "CHG-3") in [(f["rule"], f["change"]) for f in g["findings"]]
    assert ("missing", "CHG-1") in [(f["kind"], f["change"]) for f in g["findings"]]


def test_empty_answer(weekend):
    assert grade(weekend, "I would need more information.")["verdict"] == "Reject"


def test_a_disputed_finding_needs_a_reason_and_then_changes_the_verdict(weekend, answers):
    g = grade(weekend, answers["C"])
    key = g["findings"][0]["key"]
    assert grade(weekend, answers["C"], {key: "  "})["verdict"] == "Revise"
    assert grade(weekend, answers["C"], {key: "Client asked for a single move per night"})["verdict"] == "Accept"


def test_no_verdict_blames_the_answer_when_the_brief_has_no_solution(night):
    g = grade(night, "CHG-1 Wed 22:00, Network lead")
    assert g["solvable"] is False and g["verdict"] == "Brief broken"


BLOCKS = """The Security lead approved CHG-1, so they cannot carry it out. CHG-4 cannot start before Sun 00:30.

**CHG-1 - Firewall security patch**
Sat 22:00 to 23:15 | Network lead

**CHG-5 - ERP application release**
Follows CHG-4 at Sun 03:00, ends 04:00. Database lead (the Systems lead goes off shift at 04:00).

**CHG-4 - ERP database upgrade**
Runs Sun 00:30 to 03:00 under the Database lead, after the backup completes at Sun 00:30.
"""


def test_remarks_around_a_step_do_not_change_it(weekend):
    assert slots(weekend, BLOCKS) == {"CHG-1": ("Sat 22:00", "Network lead"), "CHG-5": ("Sun 03:00", "Database lead"),
                                      "CHG-4": ("Sun 00:30", "Database lead")}


def test_running_prose_with_two_changes_in_a_sentence(weekend):
    text = ("At 22:00 the Network lead moves on to the firewall patch, and the Systems lead begins the file share move "
            "at 22:00. The DBA starts the ERP database upgrade at 00:30 on Sunday and the ERP application release at "
            "03:00 on Sunday. After CHG-4 finishes at 03:00 nothing else starts.")
    got = slots(weekend, text)
    assert got["CHG-6"] == ("Sat 22:00", "Systems lead") and got["CHG-1"] == ("Sat 22:00", "Network lead")
    assert got["CHG-4"][0] == "Sun 00:30" and got["CHG-5"][0] == "Sun 03:00"


def test_a_change_named_without_a_readable_time_is_not_called_a_mistake(weekend, answers):
    g = grade(weekend, answers["B"].replace("CHG-3 Sat 20:00", "CHG-3 first thing in the evening"))
    assert g["verdict"] == "Unclear"
    assert [(f["kind"], f["about"], f["change"]) for f in g["findings"]] == [("missing", "time", "CHG-3")]
