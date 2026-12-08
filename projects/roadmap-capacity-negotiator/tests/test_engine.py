import pytest

from rcn import draft, engine
from rcn.library import LABELLED


def test_selftest_all_pass():
    assert all(r["ok"] for r in engine.selftest())


def test_base_budgets_add_up():
    for b in engine.plan()["budgets"]:
        assert b["available"] == b["capacity"] - b["bug_reserve"] - b["oncall"] - b["slo_freeze"] + b["borrowed"]
        assert b["committed"] + b["idle"] == b["available"]


def test_hard_deadlines_first_and_scenario_late():
    base = engine.plan()
    assert next(i for i in base["items"] if i["id"] == "R2")["start"] == 0.0
    late = engine.plan({"lose_runtime"})
    assert late["blocked"] and "R2" in engine.diff(base, late)["late"]


def test_borrowing_bug_reserve_blocks():
    p = engine.plan({"borrow_bugs"})
    assert p["blocked"] and "fix-bugs-first" in p["policy"][0]


def test_intake_bumps_lower_density_item():
    base = engine.plan()
    p = engine.plan(extra=[engine.intake_item(1200, "Sales", "connectors", "L")])
    d = engine.diff(base, p)
    assert d["bumped"] == ["R3"] and d["newly_committed"] == ["N1"]


def test_hiring_one_per_quarter_and_not_when_budget_spent():
    h = engine.plan()["hiring"]
    assert [t["team"] for t in h["teams"] if t["verdict"] == "hire"] == ["runtime"]
    conn = next(t for t in h["teams"] if t["team"] == "connectors")
    assert conn["verdict"] == "no" and "SLO" in conn["why"]


def test_baseline_on_labelled_set():
    assert all(engine.baseline(t)["size"] == s for t, _, s in LABELLED)
    assert sum(engine.baseline(t)["team"] == tm for t, tm, _ in LABELLED) >= 12


@pytest.mark.parametrize("text,want", [
    ("team=runtime; size=L", {"team": "runtime", "size": "L"}),
    ("Team: AI, size: s.", {"team": "ai", "size": "S"}),
    ("team=marketing; size=M", None),
    ("I think connectors", None),
])
def test_parse_answer(text, want):
    assert engine.parse_answer(text) == want


def test_guards_all_behave():
    assert all(c["ok"] for c in draft.guard_cases(engine.plan()))
