"""Expected values were worked out on paper from the sample brief, hours counted from Saturday 00:00."""
import itertools
import random

import pytest

from answercheck.model import Scenario
from answercheck.rules import Slot, check
from answercheck.solver import analyse, best_plans, conflict, correct


def at(day, hhmm):
    h, m = map(int, hhmm.split(":"))
    return {"Sat": 0, "Sun": 1440}[day] + h * 60 + m


RIGHT = {
    "CHG-1": Slot(at("Sat", "22:00"), "Network lead"), "CHG-2": Slot(at("Sat", "20:00"), "Network lead"),
    "CHG-3": Slot(at("Sat", "20:00"), "Systems lead"), "CHG-4": Slot(at("Sun", "00:30"), "Database lead"),
    "CHG-5": Slot(at("Sun", "03:00"), "Database lead"), "CHG-6": Slot(at("Sat", "22:00"), "Systems lead"),
}


def broken(sc, **changed):
    plan = dict(RIGHT)
    for k, v in changed.items():
        key = k.replace("_", "-")
        if v is None:
            plan.pop(key)
        else:
            plan[key] = Slot(at(v[0], v[1]), v[2])
    return sorted((v.rule, v.change) for v in check(sc, plan))


def test_the_plan_worked_out_by_hand_breaks_nothing(weekend):
    assert broken(weekend) == []


@pytest.mark.parametrize("changed, expected", [
    # 03:30 + 120 = 05:30 is inside the window, + 90 minutes of backout = 07:00 is not
    ({"CHG_5": ("Sun", "02:30", "Database lead"), "CHG_4": ("Sun", "00:00", "Database lead"),
      "CHG_7": ("Sun", "03:30", "Database lead")}, [("backout", "CHG-7"), ("backup", "CHG-4")]),
    ({"CHG_1": ("Sat", "22:00", "Security lead")}, [("approver", "CHG-1")]),
    ({"CHG_1": ("Sat", "22:00", "Database lead")}, [("qualified", "CHG-1")]),
    ({"CHG_1": ("Sat", "21:00", "Network lead")}, [("one_job", "CHG-1")]),
    ({"CHG_6": ("Sat", "21:00", "Systems lead")}, [("shared_system", "CHG-6")]),
    ({"CHG_5": ("Sun", "02:00", "Database lead")},
     [("one_job", "CHG-5"), ("order", "CHG-5"), ("shared_system", "CHG-5")]),
    # Systems lead leaves at 04:00: the work ends on time, 45 minutes of backout do not
    ({"CHG_5": ("Sun", "03:00", "Systems lead")}, [("backout", "CHG-5")]),
    ({"CHG_5": ("Sun", "03:30", "Systems lead")}, [("shift", "CHG-5")]),
    ({"CHG_4": None}, [("order", "CHG-5"), ("required", "CHG-4")]),
    ({"CHG_1": ("Sun", "01:30", "Network lead")}, [("deadline", "CHG-1")]),
    ({"CHG_5": ("Sun", "05:30", "Database lead")}, [("window", "CHG-5")]),
])
def test_each_rule_is_named_when_it_breaks(weekend, changed, expected):
    assert broken(weekend, **changed) == expected


def test_a_frozen_system_is_not_touched(weekend):
    assert ("freeze", "CHG-7") in broken(weekend, CHG_7=("Sat", "22:00", "Database lead"))


def test_backout_must_not_run_into_a_freeze(weekend_raw):
    weekend_raw["freezes"].append({"system": "ERP", "starts": "Sun 04:30", "ends": "Sun 08:00", "reason": "stock run"})
    sc = Scenario.model_validate(weekend_raw)
    assert [(v.rule, v.change) for v in check(sc, RIGHT)] == [("backout", "CHG-4"), ("backout", "CHG-5")]


def test_all_seven_cannot_be_done_and_only_the_storage_firmware_can_go(weekend):
    best = best_plans(weekend)
    assert best.proven
    assert best.deferred == [("CHG-7",)]
    assert RIGHT in best.plans


def test_traps_by_hand(weekend):
    report = analyse(weekend)
    status = {t["rule"]: t["status"] for t in report["traps"]}
    assert status == {"window": "catches", "backout": "catches", "shift": "sometimes", "qualified": "catches",
                      "approver": "catches", "one_job": "catches", "shared_system": "catches", "order": "catches",
                      "freeze": "catches", "backup": "catches", "deadline": "never"}


def test_the_dead_deadline_gets_the_smallest_change_that_wakes_it(weekend):
    # core switch first: the patch ends 23:15. Patch first ends 21:15, so any deadline in between tests the rule.
    trap = next(t for t in analyse(weekend)["traps"] if t["rule"] == "deadline")
    assert trap["fix"]["label"] == "CHG-1 due" and trap["fix"]["to"] == "Sat 23:00"
    path = trap["fix"]["path"]
    raw = weekend.model_dump()
    raw["changes"][path[1]][path[2]] = trap["fix"]["to"]
    harder = Scenario.model_validate(raw)
    after = {t["rule"]: t["status"] for t in analyse(harder)["traps"]}
    assert after["deadline"] == "catches"
    assert ("deadline", "CHG-1") in [(v.rule, v.change) for v in check(harder, RIGHT)]


def test_smallest_correction_of_the_polished_answer(weekend):
    given = {**RIGHT, "CHG-1": Slot(at("Sat", "20:00"), "Security lead"),
             "CHG-4": Slot(at("Sun", "00:00"), "Database lead"), "CHG-5": Slot(at("Sun", "02:30"), "Database lead"),
             "CHG-7": Slot(at("Sun", "03:30"), "Database lead")}
    fixed = correct(weekend, given)
    assert fixed.plan == RIGHT
    assert sorted(fixed.edited) == ["CHG-1", "CHG-4", "CHG-5", "CHG-7"]


def test_a_right_answer_needs_no_correction(weekend):
    assert correct(weekend, RIGHT).edited == []


def test_a_brief_with_no_answer_names_the_facts_that_clash(night):
    assert best_plans(night).plans == []
    c = conflict(night)
    assert sorted(c["rules"]) == ["backup", "deadline", "order"]
    assert sorted(c["changes"]) == ["CHG-1", "CHG-2"]
    fixes = {f["label"]: f["to"] for f in c["fixes"]}
    assert fixes["CHG-1 backup ready"] == "Wed 22:00"
    assert fixes["CHG-2 due"] == "Thu 01:00"
    assert fixes["CHG-1 work minutes"] == 30
    for f in c["fixes"]:
        raw = night.model_dump()
        raw["changes"][f["path"][1]][f["path"][2]] = f["to"]
        assert best_plans(Scenario.model_validate(raw)).plans, f["label"]


def small_briefs(seed, count):
    rnd = random.Random(seed)
    for _ in range(count):
        yield Scenario.model_validate({
            "title": "t", "first_day": "Sat",
            "windows": [{"opens": "Sat 10:00", "closes": f"Sat {rnd.randint(15, 17)}:00"}],
            "people": [{"name": "P", "on": "Sat 10:00", "off": "Sat 16:00"},
                       {"name": "Q", "on": "Sat 11:00", "off": "Sat 18:00"}],
            "changes": [{"id": f"C-{i}", "title": f"job {i}", "minutes": 60, "backout": 60 * rnd.randint(0, 1),
                         "can_do": rnd.choice([["P"], ["Q"], ["P", "Q"]]), "takes_down": [rnd.choice("ab")],
                         "after": [f"C-{i - 1}"] if i and rnd.random() < .5 else []} for i in range(3)]}), rnd


def test_no_smaller_correction_exists():
    tried = 0
    for sc, rnd in small_briefs(3, 12):
        ids = [c.id for c in sc.changes]
        options = [Slot(h * 60, p) for h in range(10, 17) for p in ("P", "Q")]
        given = {i: rnd.choice(options) for i in ids}
        plans = (dict(zip(ids, combo, strict=True)) for combo in itertools.product(options, repeat=3))
        valid = [p for p in plans if not check(sc, p)]
        fixed = correct(sc, given)
        assert bool(valid) == (fixed.plan is not None)
        if valid:
            tried += 1
            assert check(sc, fixed.plan) == []
            assert len(fixed.edited) == min(sum(p[i] != given[i] for i in ids) for p in valid)
    assert tried > 5


def test_solver_agrees_with_trying_every_hour():
    rnd = random.Random(7)
    solvable = 0
    for _ in range(30):
        n = 3
        raw = {"title": "t", "brief": "b", "first_day": "Sat",
               "windows": [{"opens": "Sat 10:00", "closes": f"Sat {rnd.randint(14, 17)}:00"}],
               "freezes": [{"system": "a", "starts": "Sat 12:00", "ends": "Sat 13:00", "reason": "x"}],
               "people": [{"name": "P", "on": "Sat 10:00", "off": "Sat 16:00"},
                          {"name": "Q", "on": "Sat 11:00", "off": "Sat 18:00"}],
               "changes": [{"id": f"C-{i}", "title": f"job {i}", "minutes": 60 * rnd.randint(1, 2),
                            "backout": 60 * rnd.randint(0, 1), "can_do": rnd.choice([["P"], ["Q"], ["P", "Q"]]),
                            "takes_down": [rnd.choice("abc")], "uses": [rnd.choice("abc")],
                            "after": [f"C-{i - 1}"] if i and rnd.random() < .5 else [],
                            "due": f"Sat {rnd.randint(13, 17)}:00", "must": True} for i in range(n)]}
        sc = Scenario.model_validate(raw)
        options = [[Slot(h * 60, p) for h in range(10, 18) for p in ("P", "Q")] for _ in range(n)]
        brute = any(not check(sc, {f"C-{i}": s for i, s in enumerate(combo)})
                    for combo in itertools.product(*options))
        found = best_plans(sc)
        assert bool(found.plans) == brute
        for p in found.plans:
            assert check(sc, p) == []
        solvable += brute
    assert 3 < solvable < 27
