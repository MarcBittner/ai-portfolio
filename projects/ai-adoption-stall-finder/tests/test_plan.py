import time

from build import ALWAYS, LAPSED, Company

from stallfinder.loader import load
from stallfinder.plan import cost, make_plan
from stallfinder.rules import diagnose


def grp(gid, value, steps, state="stalled"):
    return {"id": gid, "name": gid, "state": state, "room": {"people": value, "hours": float(value)},
            "steps": [{"action": a, "hours": h, "days": d, "weeks": w} for a, h, d, w in steps]}


def test_workshop_cost_follows_the_number_of_people():
    # 20 to a session, two sessions a day, one day to travel, 8 hours to prepare and 4 a session.
    assert cost("workshop", 20) == (12, 2, 1)
    assert cost("workshop", 21) == (16, 2, 1)
    assert cost("workshop", 41) == (20, 3, 1)


def test_two_small_groups_beat_the_single_largest_one():
    big = grp("big", 10, [("workshop", 20, 2, 1)])
    a, b = grp("a", 7, [("manager", 10, 1, 1)]), grp("b", 6, [("manager", 10, 1, 1)])
    p = make_plan([big, a, b], hours=20, days=2, weeks=12, must=[])
    assert {x["id"] for x in p["chosen"]} == {"a", "b"} and p["gain_hours"] == 13
    assert p["left_out"][0]["id"] == "big"


def test_travel_days_bind_as_well_as_hours():
    a, b = grp("a", 9, [("job", 5, 3, 1)]), grp("b", 5, [("manager", 5, 0, 1)])
    p = make_plan([a, b], hours=50, days=2, weeks=12, must=[])
    assert [x["id"] for x in p["chosen"]] == ["b"] and "travel" in p["left_out"][0]["why"]


def test_insisting_on_a_group_shows_what_it_costs():
    big = grp("big", 10, [("workshop", 20, 2, 1)])
    a, b = grp("a", 7, [("manager", 10, 1, 1)]), grp("b", 6, [("manager", 10, 1, 1)])
    p = make_plan([big, a, b], hours=20, days=2, weeks=12, must=["big"])
    assert [x["id"] for x in p["chosen"]] == ["big"] and p["price_of_must"] == 3


def test_insisting_on_what_cannot_fit_is_refused_and_the_rest_still_planned():
    p = make_plan([grp("big", 10, [("workshop", 30, 2, 1)]), grp("a", 1, [("manager", 3, 0, 1)])],
                  hours=20, days=2, weeks=12, must=["big"])
    assert [x["id"] for x in p["chosen"]] == ["a"]
    assert p["left_out"][0]["id"] == "big" and p["left_out"][0]["must"]


def test_one_trainer_is_never_in_two_places_in_the_same_week():
    groups = [grp(k, 5, [("workshop", 5, 2, 1)]) for k in "abc"]
    p = make_plan(groups, hours=50, days=10, weeks=12, must=[])
    assert sorted(s["start"] for g in p["chosen"] for s in g["steps"]) == [1, 2, 3]


def test_steps_wait_for_the_one_before():
    p = make_plan([grp("a", 5, [("approve", 6, 0, 6), ("workshop", 12, 2, 1)])], 50, 10, 12, [])
    assert [(s["start"], s["end"]) for s in p["chosen"][0]["steps"]] == [(1, 6), (7, 7)]


def test_work_that_ends_after_the_quarter_is_left_out():
    p = make_plan([grp("a", 5, [("approve", 6, 0, 6), ("access", 8, 1, 4), ("replace", 6, 0, 3)])], 50, 10, 12, [])
    assert p["chosen"] == [] and "week 13" in p["left_out"][0]["why"]


def test_unsafe_groups_are_in_the_plan_without_being_asked():
    unsafe = grp("u", 0, [("approve", 6, 0, 6)], state="unsafe")
    p = make_plan([unsafe, grp("a", 9, [("job", 10, 0, 1)])], hours=10, days=5, weeks=12, must=[])
    assert [x["id"] for x in p["chosen"]] == ["u"]


def test_room_uses_the_working_group_with_the_same_function():
    c = Company().group(site="Dock").add(10, weeks=ALWAYS, runs=4)  # 4 x 30 min = 2 h a person a week
    c.group(site="Head", function="Accounts").add(10, weeks=ALWAYS, runs=1)
    c.group().add(4, weeks=ALWAYS).add(16, weeks=LAPSED, score="")
    g = next(g for g in diagnose(load(c.files()), {}, 50)["groups"] if g["id"] == "mill|buying")
    # Goal 10 of 20, now 4: six more people at two hours.
    assert g["room"]["people"] == 6 and g["room"]["hours"] == 12 and g["room"]["like"] == "Dock Buying"


def test_room_names_every_group_behind_the_average():
    c = Company().group(site="Dock").add(10, weeks=ALWAYS, runs=4).group(site="Yard").add(10, weeks=ALWAYS, runs=2)
    c.group().add(4, weeks=ALWAYS).add(16, weeks=LAPSED, score="")
    g = next(g for g in diagnose(load(c.files()), {}, 50)["groups"] if g["id"] == "mill|buying")
    # 20 h and 10 h over 20 people is 1.5 each.
    assert g["room"]["each"] == 1.5 and g["room"]["like"] == "Dock Buying and Yard Buying"


def test_room_without_a_twin_uses_the_groups_own_minutes_before_the_company_average():
    c = Company().group(site="Dock").add(10, weeks=ALWAYS, runs=4)
    c.group(site="Mill", function="Floor", manager="no").add(5, weeks=ALWAYS, runs=1).add(15, weeks=LAPSED)
    g = next(g for g in diagnose(load(c.files()), {}, 50)["groups"] if g["id"] == "mill|floor")
    assert g["room"]["each"] == 0.5 and g["room"]["hours"] == 2.5


def test_forty_groups_are_planned_quickly_and_within_both_limits():
    groups = [grp(f"g{i}", 3 + i * 7 % 11, [("workshop", 7 + i * 5 % 23, i % 4, 1)]) for i in range(40)]
    began = time.perf_counter()
    p = make_plan(groups, hours=500, days=60, weeks=26, must=[])
    assert time.perf_counter() - began < 10
    assert p["hours_used"] <= 500 and p["days_used"] <= 60
