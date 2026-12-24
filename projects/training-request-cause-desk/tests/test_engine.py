"""Every expected number here was worked out by hand from the cell sizes beside it."""
import pytest

from causedesk.engine import Request, Settings, assess, compare, observation_list, queue
from causedesk.table import BadTable, add_checks, parse

HEAD = "person,opportunities,correct"


def table(columns, *cells):
    """Each cell is (people, opportunities each, correct each, values...). Neighbours differ by one either way."""
    rows, n = [f"{HEAD}{''.join(',' + c for c in columns)}"], 0
    for people, tries, right, *values in cells:
        for i in range(people):
            n += 1
            rows.append(",".join(map(str, [f"P{n:03}", tries, right + (1 if i % 2 else -1), *values])))
    return "\n".join(rows)


def request(csv, target=90, **more):
    return Request(id="r", title="T", metric="handled correctly", target=target, audience=1000, course_hours=200,
                   seat_minutes=60, csv=csv, evidence=more.pop("evidence", []), **more)


# 60 course + new screen at 22/25, 20 no course + new screen at 22/25,
# 20 course + old screen at 15/25, 60 no course + old screen at 15/25.
TRAP = table(["took_course", "working_tool"],
             (60, 25, 22, "yes", "yes"), (20, 25, 22, "no", "yes"), (20, 25, 15, "yes", "no"), (60, 25, 15, "no", "no"))


def test_the_course_looks_good_until_like_is_compared_with_like():
    c = compare(parse(TRAP), "took_course", ["working_tool"])
    # Raw: (60*22 + 20*15)/(80*25) = 81%, (20*22 + 60*15)/(80*25) = 67%.
    assert (c.raw_yes, c.raw_no) == (pytest.approx(81), pytest.approx(67))
    assert (c.like_yes, c.like_no) == (pytest.approx(74), pytest.approx(74))
    assert c.diff == pytest.approx(0)


def test_decision_is_to_fix_the_tool_and_not_build():
    checks = "\n".join(f"P{n:03},{'no' if n in (81, 101) else 'yes'}" for n in range(81, 111))
    a = assess(request(add_checks(TRAP, checks)))
    # Rate (80*22 + 80*15)/(160*25) = 74%. Tool: 88 - 60 = 28 points for the half without it = 14.
    assert a.rate == pytest.approx(74) and a.gap == pytest.approx(16)
    tool = a.option("tool")
    assert tool.status == "shown" and tool.closes == pytest.approx(14)
    assert a.option("course").status == "ruled_out"
    # Of the 30 checked, two cannot do it: 2 of 30 people, about 7% of the shortfall.
    assert a.option("skill").status == "ruled_out" and a.option("skill").ceiling < 10
    assert (a.decision, a.design_hours) == ("fix", 0)


def test_two_changes_given_to_the_same_people_cannot_be_told_apart():
    csv = table(["took_course", "clear_guidance"], (40, 20, 17, "yes", "yes"), (40, 20, 12, "no", "no"))
    a = assess(request(csv))
    assert a.option("guidance").status == a.option("course").status == "tangled"
    assert a.decision == "not_ready" and a.design_hours == 0
    assert any("same people" in s.text for s in a.next_steps)


def test_a_dozen_people_who_break_the_tangle_are_enough_to_settle_it():
    csv = table(["took_course", "clear_guidance"], (40, 20, 17, "yes", "yes"), (40, 20, 12, "no", "no"),
                (12, 20, 17, "no", "yes"))
    a = assess(request(csv))
    # Guide with no course either way: 85% against 60%.
    assert a.option("guidance").diff == pytest.approx(25) and a.option("guidance").status == "shown"
    assert a.option("course").status == "ruled_out"
    assert a.decision == "job_aid" and a.design_hours == Settings().job_aid_hours


SKILL = ["took_course", "skill_check"]


def test_a_skill_gap_most_people_share_backs_the_course():
    csv = table(SKILL, (20, 20, 18, "yes", "yes"), (30, 20, 12, "no", "no"))
    a = assess(request(csv))
    # Rate (20*18 + 30*12)/1000 = 72%. Passing is worth 30 points to the 60% who fail = 18, the whole gap.
    assert a.option("skill").closes == pytest.approx(18) and a.gap == pytest.approx(18)
    assert (a.decision, a.design_hours, a.reached) == ("build", 200, 600)


def test_a_course_that_moved_nothing_is_not_repeated():
    csv = table(SKILL, (20, 20, 18, "yes", "yes"), (20, 20, 18, "no", "yes"),
                (30, 20, 12, "yes", "no"), (30, 20, 12, "no", "no"))
    a = assess(request(csv))
    assert a.option("course").status == "ruled_out" and a.option("skill").status == "shown"
    assert (a.decision, a.design_hours) == ("practice", Settings().practice_hours)


def test_skill_held_by_few_gets_practice_for_those_few():
    csv = table(["skill_check"], (60, 20, 18, "yes"), (20, 20, 8, "no"))
    a = assess(request(csv))
    # Rate 77.5%, gap 12.5, passing is worth 50 points to a quarter = 12.5.
    assert a.option("skill").closes == pytest.approx(12.5)
    assert (a.decision, a.reached) == ("practice", 250)


def test_skill_and_workload_together_put_the_fix_first():
    csv = table(["enough_time", "skill_check"], (20, 20, 17, "yes", "yes"), (20, 20, 13, "yes", "no"),
                (20, 20, 12, "no", "yes"), (20, 20, 8, "no", "no"))
    a = assess(request(csv, target=80))
    # Time: 85-60 and 65-40 are both 25 points, for half the work. Skill: 20 points for half the people.
    assert a.option("time").closes == pytest.approx(12.5) and a.option("skill").closes == pytest.approx(10)
    assert a.decision == "fix_then_build" and a.held


def test_no_skill_check_means_no_course_yet_and_a_drawn_list():
    a = assess(request(table(["clear_guidance"], (40, 20, 12, "yes"), (40, 20, 12, "no"))))
    assert a.option("skill").status == "not_tested" and a.option("guidance").status == "ruled_out"
    assert a.decision == "not_ready"
    step = next(s for s in a.next_steps if s.kind == "watch")
    assert len(step.people) == 24 and len(set(step.people)) == 24


def test_the_drawn_list_is_fixed_and_covers_every_condition():
    people = parse(TRAP)
    drawn = observation_list(people)
    assert drawn == observation_list(list(reversed(people)))
    picked = [p for p in people if p.person in drawn]
    assert {(p.has["took_course"], p.has["working_tool"]) for p in picked} == {
        (True, True), (True, False), (False, True), (False, False)}


def test_changing_the_target_changes_the_advice():
    assert assess(request(TRAP, target=70)).decision == "no_gap"
    # 74% with target 74.2: the shortfall is inside what chance moves.
    assert assess(request(TRAP, target=74.2)).decision == "no_gap"


def test_a_raised_cause_nobody_measured_holds_a_course_that_explains_too_little():
    csv = table(SKILL, (30, 20, 13, "yes", "yes"), (30, 20, 11, "no", "no"))
    said = [{"cause": "goals", "direction": "for", "quote": "We are measured on speed.", "speaker": "Agent",
             "own_work": True, "source": "rules", "keep": True}]
    notes = "Agent: We are measured on speed."
    # Skill closes 5 of a 30 point gap.
    held = assess(request(csv, notes=notes, evidence=said))
    assert held.option("skill").closes == pytest.approx(5) and held.decision == "not_ready"
    said[0]["keep"] = False
    assert assess(request(csv, notes=notes, evidence=said)).decision == "build"


def test_too_few_people_never_prove_a_cause():
    csv = table(["working_tool"], (4, 20, 18, "yes"), (4, 20, 8, "no"))
    a = assess(request(csv))
    assert a.option("tool").status == "unsettled" and a.decision == "not_ready"


def test_a_small_fix_with_skill_unchecked_does_not_close_the_door_on_a_course():
    # The tool is worth 5 points to half the people = 2.5 of a 17.5 point gap. Nobody was watched.
    csv = table(["working_tool"], (40, 20, 15, "yes"), (40, 20, 14, "no"))
    a = assess(request(csv))
    assert a.option("tool").closes == pytest.approx(2.5) and a.gap == pytest.approx(17.5)
    assert a.decision == "fix" and a.headline.startswith("Do not build the course yet.")


def test_a_last_course_that_helped_is_not_called_unknown():
    # Course: 90% against 60% for half the people = 15, the whole gap. Nobody was watched.
    csv = table(["took_course"], (40, 20, 18, "yes"), (40, 20, 12, "no"))
    a = assess(request(csv))
    assert a.option("course").status == "shown" and a.decision == "not_ready"
    assert "The last course helped" in a.headline and "15 of the 15 points" in a.reason


def test_a_course_that_helped_people_who_can_already_do_it_is_named_as_a_contradiction():
    csv = table(SKILL, (40, 20, 18, "yes", "yes"), (40, 20, 12, "no", "yes"))
    a = assess(request(csv))
    assert a.option("skill").status == "ruled_out" and a.option("course").status == "shown"
    assert a.decision == "not_ready" and "do not agree" in a.headline


def test_the_money_shows_its_sum():
    csv = table(["working_tool"], (40, 20, 18, "yes"), (40, 20, 12, "no"))
    a = assess(request(csv, miss_cost=2))
    # 1,000 people x 20 a month x 12 months x 15 points x $2.
    assert a.value == pytest.approx(72_000)
    assert a.value_sum == "1,000 people x 20 a month x 12 months x 15 points x $2 a miss"


def test_capacity_goes_to_the_work_that_returns_most_per_hour():
    csv = table(SKILL, (20, 20, 18, "yes", "yes"), (30, 20, 12, "no", "no"))
    small = request(csv, miss_cost=1).model_copy(update={"id": "low"})
    big = request(csv, miss_cost=50).model_copy(update={"id": "high"})
    q = queue([small, big], Settings(capacity_hours=300))
    assert [(i.id, i.fits) for i in q.items] == [("low", False), ("high", True)]
    assert (q.asked, q.backed) == (400, 400)
    assert all(i.fits for i in queue([small, big], Settings(capacity_hours=400)).items)


@pytest.mark.parametrize("csv, word", [
    ("", "empty"), ("person,opportunities\nA,3", "correct"), (f"{HEAD}\nA,3,5", "line 2"),
    (f"{HEAD}\nA,3,1\nA,3,1", "twice"), (f"{HEAD}\nA,0,0", "line 2"), (f"{HEAD}\nA,x,1", "line 2"),
    (f"{HEAD},mood\nA,3,1,ok", "mood"), (f"{HEAD},working_tool\nA,3,1,maybe", "yes or no"),
    (f"{HEAD}\nA,3", "line 2"), (HEAD, "no people")])
def test_bad_tables_are_refused_with_the_place(csv, word):
    with pytest.raises(BadTable, match=word):
        parse(csv)


def test_spreadsheet_quirks_are_read():
    people = parse("\ufeffPerson;Opportunities;Correct;Took_course\r\nA;4;2;Y\r\n\r\nB;4;2;\r\n")
    assert [p.has["took_course"] for p in people] == [True, None]


def test_check_sheet_rejects_people_who_are_not_in_the_table():
    with pytest.raises(BadTable, match="Z9"):
        add_checks(TRAP, "Z9,yes")
    with pytest.raises(BadTable, match="sheet line 2: the result"):
        add_checks(TRAP, "P001,yes\nP002,maybe")


def test_a_quote_can_hold_a_course_but_not_approve_one():
    """Every cause, for and against, on a table that backs nothing: no quote turns it into work to build."""
    csv = table(["clear_guidance"], (40, 20, 12, "yes"), (40, 20, 12, "no"))
    for cause in ("skill", "tool", "guidance", "time", "goals"):
        for direction in ("for", "against"):
            said = [{"cause": cause, "direction": direction, "quote": "It is what it is.", "speaker": "A",
                     "own_work": True, "source": "model", "keep": True}]
            a = assess(request(csv, notes="A: It is what it is.", evidence=said))
            assert (a.decision, a.design_hours) == ("not_ready", 0)
