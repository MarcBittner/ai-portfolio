import math

from releasegate import rollout, rules
from releasegate.data import SAMPLES
from releasegate.intake import extract

CTX = {"budget_used": 9.0}


def spec(name):
    return extract(SAMPLES[name]["text"])[0]


def ids(s, ctx=CTX):
    return {f["rule_id"] for f in rules.evaluate(s, ctx)}


def test_intake_reads_the_risky_migration():
    s, ev = extract(SAMPLES["month-end-migration"]["text"])
    assert (s["service"], s["version"], s["scope"], s["tenants"]) == ("account-opening-api", "2.41", "all", 112)
    assert s["migration"] and s["destructive"] and s["rows"] == 38_000_000 and s["test_rows"] == 10_000
    assert (s["day"], s["hour"], s["month_end"], s["rollback"]) == ("fri", 16, True, "untested")
    assert math.isclose(s["cost_delta"], 4 * 0.192 * 730)
    assert "Friday" in ev["day"]


def test_no_schema_change_is_not_a_migration():
    assert not spec("limit-config")["migration"]
    assert spec("limit-config")["scope"] == "one"


def test_blackout_windows():
    s = spec("limit-config")
    assert rules.in_blackout({**s, "day": "fri", "hour": 15}) == "Friday afternoon"
    assert rules.in_blackout({**s, "day": "fri", "hour": 11}) is None
    assert rules.in_blackout({**s, "day": "sun"}) == "weekend"


def test_findings_for_each_sample():
    assert ids(spec("month-end-migration")) == {"CH-001", "CH-002", "CH-003", "CH-004", "CH-006", "CH-009"}
    assert ids(spec("iam-and-nodes")) == {"CH-002", "CH-005", "CH-009"}
    assert ids(spec("limit-config")) == set() and ids(spec("library-bump")) == set()


def test_budget_math_and_freeze():
    assert rules.BUDGET_MIN == 21.6
    assert "CH-007" not in ids(spec("library-bump"))
    assert "CH-008" in ids(spec("library-bump"), {"budget_used": 17.0})
    assert "CH-007" in ids(spec("library-bump"), {"budget_used": 21.6})


def test_defaults_clear_every_fixable_finding():
    s = spec("month-end-migration")
    assert not rules.evaluate(rules.apply_all(s, CTX), CTX)


def test_freeze_has_no_default_fix():
    s = spec("library-bump")
    ctx = {"budget_used": 30.0}
    assert {f["rule_id"] for f in rules.evaluate(rules.apply_all(s, ctx), ctx)} == {"CH-007"}


def test_gated_rollout_burns_less_than_big_bang():
    s = spec("month-end-migration")
    pl = rollout.plan(s, rules.evaluate(s, CTX), CTX)
    assert [r["share"] for r in pl["rings"]] == [1, 5, 25, 50, 100] and pl["risk"]["level"] == "high"
    sim = rollout.simulate(s, pl, CTX)
    assert sim["tripped"] == "25% of banks" and sim["rolled_back"]
    assert sim["gated_burn_min"] == 11.75 and sim["big_bang_burn_min"] == 53.0
    assert sim["big_bang_breaches_contract"] and sim["gated_remaining_min"] == 0.85


def test_fixed_change_rehearses_clean_and_cheap():
    s = rules.apply_all(spec("month-end-migration"), CTX)
    pl = rollout.plan(s, rules.evaluate(s, CTX), CTX)
    sim = rollout.simulate(s, pl, CTX)
    assert not sim["rolled_back"] and sim["gated_burn_min"] == 0 and pl["rollback_min"] == 6


def test_low_budget_doubles_bake_and_adds_checkpoint():
    s = spec("library-bump")
    ctx = {"budget_used": 17.0}
    pl = rollout.plan(s, rules.evaluate(s, ctx), ctx)
    assert pl["rings"][0]["bake_min"] == 20 and pl["human_checkpoint"]
