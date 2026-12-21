from rhythm import engine
from rhythm.data import MAX_ACTIVE_CHANGES, TEAMS

T = {t["id"]: t for t in TEAMS}


def test_change_needs_cto_and_area_lead():
    r = engine.priorities(T["informal"], {})
    by = {x["id"]: x for x in r["rows"]}
    assert by["p1"]["status"] == "agreed"
    assert by["p2"]["missing"] == ["Marcus"]
    assert by["p3"]["missing"] == ["CTO", "Dana"]


def test_unknown_practice_holds_the_plan():
    assert engine.priorities(T["informal"], {})["verdict"] == "hold"
    assert engine.priorities(T["steady"], {})["verdict"] == "ready"


def test_more_than_three_agreed_changes_are_queued():
    r = engine.priorities(T["overloaded"], {})
    assert r["agreed"] == 5 and r["over"] == 5 - MAX_ACTIVE_CHANGES


def test_overdue_one_on_ones_clear_when_held():
    before = engine.one_on_ones(T["informal"], {})
    assert before["overdue"] == 5 and before["no_expectations"] == 5
    after = engine.one_on_ones(T["informal"], {"Omar": "2026-12-14"})
    assert after["overdue"] == 4


def test_steady_team_is_fully_covered():
    r = engine.one_on_ones(T["steady"], {})
    assert r["overdue"] == 0 and r["covered_pct"] == 100


def test_plan_trust():
    assert engine.plan(T["steady"])["trusted"] is True
    p = engine.plan(T["overloaded"])
    assert p["trusted"] is False
    assert p["safe_commitment"] < p["planned"]
    assert any("capacity" in x for x in p["reasons"])


def test_irregular_planning_is_not_a_cadence():
    p = engine.plan(T["informal"])
    assert p["steady_cadence"] is False and any("cadence" in x for x in p["reasons"])
