import random

import pytest

from hauldesk.planning import Closure, Situation, alternatives, judge, make_plan, moves, situation
from hauldesk.procedures import look_up, rank
from hauldesk.reading import Fact
from hauldesk.site import BLAST, SHOVELS, TRUCKS, minutes

ALL = frozenset(TRUCKS)
NO_S3 = frozenset({"S1", "S2", "L4"})
RULES = {"exclusion_m": 500, "close_before": 30, "open_after": 30, "clay_limit": 12, "dispatcher_moves": 3}


def test_tonnes_by_hand():
    s = Situation(minutes("13:40"), ALL, NO_S3)
    got = judge(s, {"T01": "S1", "T04": "S2", "T11": "L4"})
    # S1: 220 t every 22 min = 600 t/h. S2: 220 every 26 = 507.7. L4: 130 every 16 = 487.5. Two hours.
    assert (got["ore"], got["waste"]) == (2215, 975)
    # (600 x 16 + 507.7 x 8) / 1107.7 = 12.3, over the limit of 12
    assert got["clay"] == 12.3
    assert got["faults"] == ["Clay in the crusher feed reaches 12.3%. The limit is 12%."]


def test_blast_moves_s1_to_the_longer_ramp_by_hand():
    s, _ = situation(minutes("13:40"), {}, BLAST, RULES)
    assert s.closures == (Closure("Ramp B", minutes("14:00"), minutes("15:00"), "blast 14:30"),)
    got = judge(s, {"T01": "S1"})
    # 600 t/h for 20 + 40 min on Ramp B, 220 x 60 / 30 = 440 t/h for the hour on Ramp C
    assert got["ore"] == 600 + 440
    assert [t["roads"]["S1"] for t in got["timeline"]] == ["Ramp B", "Ramp C", "Ramp B"]


def test_the_old_radius_would_have_left_the_ramp_open():
    s, _ = situation(minutes("13:40"), {}, BLAST, RULES | {"exclusion_m": 300})
    assert s.closures == ()


def test_unknown_blast_closes_the_ramp_for_the_whole_window():
    s, notes = situation(minutes("13:40"), {}, None, RULES)
    assert [(c.road, c.start, c.end) for c in s.closures] == [("Ramp B", minutes("13:40"), minutes("15:40"))]
    assert notes


def base(blast=BLAST, rules=RULES):
    return situation(minutes("13:40"), {"S3": Fact(1, "S3", "down", "17:00", "")}, blast, rules)[0]


def test_both_habits_break_the_clay_limit_and_the_plan_fills_the_crusher():
    wait, nearest = alternatives(base())
    plan, used = make_plan(base())
    ours = judge(used, plan)
    assert ours["faults"] == []
    assert (ours["ore"], ours["waste"]) == (8800, 975)  # 4,400 t/h for two hours, and one small truck on waste
    assert "Clay" in wait["faults"][0]
    assert nearest["name"].startswith("Send them all to S1")
    assert "Clay" in nearest["faults"][0]


def test_the_plan_from_the_old_radius_looks_better_and_drives_into_the_blast():
    old_plan, old = make_plan(base(rules=RULES | {"exclusion_m": 300}))
    assert judge(old, old_plan)["waste"] == 2800
    assert judge(old, old_plan)["timeline"][0]["roads"]["S1"] == "Ramp B"
    assert judge(base(), old_plan)["ore"] < 8800


def test_closing_a_road_never_makes_the_plan_better():
    tight = base()
    more = Situation(tight.now, tight.trucks, tight.shovels, (*tight.closures, Closure("Ramp B", tight.now, tight.end, "x")))
    a, b = (judge(used, plan) for plan, used in (make_plan(tight), make_plan(more)))
    assert (a["ore"], a["waste"]) >= (b["ore"], b["waste"])


def test_big_trucks_never_go_to_the_small_loader():
    s = Situation(0, ALL, frozenset({"L4"}))
    plan, _ = make_plan(s)
    assert {t for t, u in plan.items() if u == "L4"} <= {"T09", "T10", "T11", "T12"}
    assert judge(s, {"T01": "L4"})["faults"] == ["L4 cannot load a 220 t truck (T01)."]


def test_a_passed_estimate_does_not_put_a_shovel_back_to_work():
    late = {"S2": Fact(1, "S2", "down", "13:30", "S2 down until 13:30")}
    s, _ = situation(minutes("13:40"), late, BLAST, RULES)
    assert "S2" not in s.shovels


def test_no_way_out_gives_no_plan():
    assert make_plan(Situation(0, ALL, frozenset({"S1"}))) is None  # clay of S1 alone is 16%
    assert make_plan(Situation(0, ALL, frozenset({"S2"}), (Closure("Ramp C", 0, 999, "x"),))) is None


def test_judge_finds_missing_units_waits_and_dead_ends():
    s = Situation(0, ALL - {"T04"}, NO_S3, (Closure("Ramp C", 30, 60, "x"),))
    got = judge(s, {"T04": "S2", "T05": "S2", "T07": "S3"})
    assert got["faults"] == ["T04 is not available.", "T07 is sent to S3, which is down."]
    assert got["waits"] == ["Trucks at S2 wait from 00:30 to 01:00: no open road."]
    assert got["ore"] == 762  # 507.7 t/h for an hour and a half
    shut = Situation(0, ALL, NO_S3, (Closure("Ramp C", 0, 200, "x"),))
    assert judge(shut, {"T05": "S2"})["faults"] == ["No open road from S2 in the whole window."]


@pytest.mark.parametrize("seed", range(25))
def test_the_checker_never_finds_a_fault_in_a_plan(seed):
    rng = random.Random(seed)
    trucks = frozenset(t for t in TRUCKS if rng.random() < 0.8)
    shovels = frozenset(u for u in SHOVELS if rng.random() < 0.75)
    closures = tuple(Closure(r, a, a + rng.randint(5, 90), "x") for r in ("Ramp B", "Ramp C", "Dump road")
                     if rng.random() < 0.4 for a in [rng.randint(0, 119)])
    s = Situation(0, trucks, shovels, closures)
    found = make_plan(s)
    if found is not None:
        plan, used = found
        assert judge(used, plan)["faults"] == []
        assert set(plan) == set(trucks)
        assert all(m["from"] != m["to"] for m in moves(plan, s.positions))


def test_superseded_rule_ranks_first_and_is_passed_over():
    top = rank("blast exclusion zone haul roads radius close")[0][0]
    assert (top.doc, top.revision) == ("BL-07", 3)
    found = look_up("exclusion_m")
    assert (found["value"], found["revision"]) == (500, 4)
    assert found["passed_over"] == [{"doc": "BL-07", "revision": 3, "value": 300}]


def test_all_rules_are_found():
    assert {key: look_up(key)["value"] for key in RULES} == RULES


def test_the_first_habit_is_named_after_what_it_does():
    assert alternatives(base())[0]["name"] == "Let the trucks of the stopped unit wait"
    nobody_waits = Situation(0, ALL, NO_S3, positions={t: "S1" for t in ALL})
    assert [a["name"] for a in alternatives(nobody_waits)] == ["Leave all trucks where they are"]
