import pytest
from build import ALWAYS, LAPSED, Company

from stallfinder.loader import load
from stallfinder.rules import check_idea, diagnose


def one(company, assume=(), goal=50):
    groups = diagnose(load(company.files()), {"mill|buying": list(assume)}, goal)["groups"]
    return next(g for g in groups if g["id"] == "mill|buying")


def status(g):
    return {x["key"]: x["status"] for x in g["links"]}


def test_a_habit_is_three_of_the_last_four_weeks():
    c = Company().group().add(5, weeks=(4, 5, 6)).add(5, weeks=(4, 5)).add(10, weeks=(0, 1, 2, 3))
    g = one(c)
    assert (g["habit"], g["habit_before"], g["people"]) == (5, 10, 20)


def test_below_the_goal_and_flat_is_stalled_but_rising_is_left_alone():
    assert one(Company().group().add(4, weeks=ALWAYS).add(16, weeks=LAPSED))["state"] == "stalled"
    rising = one(Company().group().add(4, weeks=(5, 6, 7)).add(16, weeks=LAPSED))
    assert rising["state"] == "growing" and rising["steps"] == []


def test_goal_exactly_met_is_working():
    assert one(Company().group().add(10, weeks=ALWAYS).add(10, weeks=LAPSED))["state"] == "working"


def test_above_the_goal_but_falling_ten_points_is_slipping():
    g = one(Company().group().add(12, weeks=ALWAYS).add(2, weeks=(0, 1, 2, 3)).add(6, weeks=LAPSED))
    assert g["state"] == "slipping"


def test_controlled_data_without_an_approved_tool_comes_before_everything():
    c = Company().group(data="controlled", approved="no", manager="no").add(2, weeks=ALWAYS).add(18, score="")
    g = one(c)
    assert g["first_break"] == "allowed"
    assert [s["action"] for s in g["steps"]] == ["approve", "workshop", "manager"]


def test_blocked_prompts_overrule_a_group_marked_open():
    c = Company().group().add(3, weeks=ALWAYS, blocked=2).add(9, weeks=LAPSED).add(8)
    g = one(c)
    assert g["first_break"] == "allowed" and g["steps"][0]["action"] == "label"
    # Two people of twelve is below both limits: noise, not a pattern.
    c = Company().group().add(2, weeks=ALWAYS, blocked=2).add(10, weeks=LAPSED).add(8)
    assert status(one(c))["allowed"] == "ok"


def test_working_group_on_unapproved_controlled_data_still_needs_action():
    g = one(Company().group(data="controlled", approved="no").add(15, weeks=ALWAYS).add(5))
    assert g["state"] == "unsafe" and g["first_break"] == "allowed"


def test_licences_under_seventy_percent_break_access():
    assert status(one(Company().group().add(14).add(6, licensed="no", score="")))["access"] == "ok"
    g = one(Company().group().add(13, weeks=LAPSED).add(7, licensed="no", score=""))
    assert g["first_break"] == "access" and g["steps"][0]["action"] == "licences"


def test_training_is_the_break_when_trained_people_use_it_and_others_do_not():
    # 5 of 5 trained people have the habit, 1 of 15 others.
    c = Company().group().add(5, weeks=ALWAYS).add(1, score="", weeks=ALWAYS).add(14, score="", weeks=LAPSED)
    g = one(c)
    assert g["first_break"] == "skill" and g["steps"][0]["action"] == "workshop"


def test_training_is_ruled_out_when_trained_people_stop_as_often():
    # 2 of 8 trained (25%) and 3 of 12 others (25%): few are trained, and it makes no difference.
    c = (Company().group(manager="no").add(2, weeks=ALWAYS).add(6, weeks=LAPSED)
         .add(3, score="", weeks=ALWAYS).add(9, score="", weeks=LAPSED))
    g = one(c)
    assert status(g)["skill"] == "ok" and g["first_break"] == "backing"
    assert "25%" in next(x for x in g["links"] if x["key"] == "skill")["evidence"]


def test_attending_without_passing_is_not_skill():
    g = one(Company().group().add(20, score="69", weeks=LAPSED))
    assert g["passed"] == 0 and g["first_break"] == "skill"


def test_people_who_tried_it_without_a_named_task_have_no_job_for_it():
    c = Company().group().add(4, weeks=ALWAYS).add(16, weeks=(2, 3), workflow="")
    g = one(c)
    assert g["first_break"] == "job"
    assert "Quote comparison" in g["steps"][0]["detail"]


def test_a_task_that_takes_longer_with_ai_is_stopped_before_managers_push_it():
    # 30 before; 22 with AI and 14 to check = 36.
    g = one(Company().group(manager="no").add(5, weeks=ALWAYS, workflow="Report draft").add(15, weeks=LAPSED,
                                                                                         workflow="Report draft"))
    assert g["first_break"] == "worth"
    assert [s["action"] for s in g["steps"]] == ["replace", "manager"]
    assert "6 minutes longer" in next(x for x in g["links"] if x["key"] == "worth")["evidence"]


def test_a_task_timed_fewer_than_five_times_is_unknown_not_good():
    g = one(Company().group().add(5, weeks=ALWAYS, workflow="Drawing summary").add(15, weeks=LAPSED,
                                                                                 workflow="Drawing summary"))
    assert status(g)["worth"] == "unknown"


def test_no_break_found_says_so_and_does_not_invent_one():
    g = one(Company().group().add(5, weeks=ALWAYS).add(15, weeks=LAPSED))
    assert g["first_break"] is None and [s["action"] for s in g["steps"]] == ["listen"]


def test_fixing_the_first_break_shows_the_next_one():
    c = Company().group(data="controlled", approved="no", manager="no").add(5, weeks=ALWAYS).add(15, weeks=LAPSED)
    assert one(c)["first_break"] == "allowed"
    after = one(c, ["allowed"])
    assert status(after)["allowed"] == "assumed" and after["first_break"] == "backing"
    done = one(c, ["allowed", "backing"])
    assert done["first_break"] is None and done["steps"] == []


def test_booked_workshops_are_kept_only_where_skill_is_the_first_break():
    keep = Company().group(booked="yes").add(5, weeks=ALWAYS).add(15, score="", weeks=LAPSED)
    assert one(keep)["workshop"]["verdict"] == "keep"
    hold = Company().group(booked="yes", data="controlled", approved="no").add(5, weeks=ALWAYS).add(15, score="")
    assert one(hold)["workshop"]["verdict"] == "hold"
    assert one(hold, ["allowed"])["workshop"]["verdict"] == "keep"


@pytest.mark.parametrize("action,verdict", [
    ("workshop", "not_the_break"), ("approve", "right"), ("manager", "too_early"), ("licences", "not_the_break")])
def test_an_idea_is_checked_against_the_chain(action, verdict):
    c = Company().group(data="controlled", approved="no", manager="no").add(5, weeks=ALWAYS).add(15, weeks=LAPSED)
    assert check_idea(one(c), action)["verdict"] == verdict


def test_groups_under_five_people_are_counted_but_never_shown():
    c = Company().group().add(10, weeks=ALWAYS).group(site="Dock").add(4, weeks=ALWAYS)
    d = diagnose(load(c.files()), {}, 50)
    assert [g["id"] for g in d["groups"]] == ["mill|buying"] and d["hidden"] == {"groups": 1, "people": 4}


def test_hours_count_only_timed_tasks_and_subtract_the_losing_ones():
    c = Company().group().add(6, weeks=ALWAYS, runs=2).add(5, weeks=ALWAYS, workflow="Report draft", runs=2)
    c.add(5, weeks=ALWAYS, workflow="Drawing summary", runs=5)
    d = diagnose(load(c.files()), {}, 50)
    # 6 people x 2 runs x 30 min = 6 h; 5 x 2 x -6 min = -1 h; 5 x 5 x 6 min = 2.5 h claimed, not counted.
    assert d["hours"] == {"timed": pytest.approx(5.0), "claimed": pytest.approx(2.5)}


def test_a_slipping_group_has_its_lost_people_to_win_back():
    c = Company().group(manager="no").add(12, weeks=ALWAYS).add(3, weeks=(0, 1, 2, 3)).add(5, weeks=LAPSED)
    assert one(c)["room"]["people"] == 3


def test_making_an_unsafe_group_safe_promises_no_hours():
    c = Company().group(site="Dock").add(10, weeks=ALWAYS)
    c.group(data="controlled", approved="no").add(6, weeks=(5, 6, 7)).add(14)
    g = one(c)
    assert g["state"] == "unsafe" and g["room"]["hours"] == 0


def test_a_short_file_is_not_said_to_cover_eight_weeks():
    c = Company().group().add(10, weeks=(3, 4, 5, 6, 7))
    f = c.files()
    f["usage"] = "\n".join(x for x in f["usage"].splitlines() if not x.startswith("2026-10-26"))
    g = diagnose(load(f), {}, 50)["groups"][0]
    assert next(x for x in g["links"] if x["key"] == "job")["evidence"].endswith("in the last five weeks.")
