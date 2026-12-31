import pytest

from pilotdesk import data, engine

BY = {e["id"]: e for e in data.ENGAGEMENTS}


def ex(name, **over):
    return {**{k: v for k, v in data.EXAMPLES[name].items() if k != "label"}, **over}


def statuses(result):
    return {c["id"]: c["status"] for c in result["checks"]}


def test_three_examples_give_three_verdicts():
    got = [engine.scope(ex(n))["verdict"] for n in ("ready", "typical", "risky")]
    assert got == ["Ready to start", "Start after fixes", "Do not start yet"]


@pytest.mark.parametrize("n,want", [(10, "stop"), (11, "fix"), (499, "fix"), (500, "pass")])
def test_cohort_size_limits(n, want):
    assert statuses(engine.scope(ex("ready", patients=n, smallest_group=11)))["cohort"] == want


@pytest.mark.parametrize("n,want", [(10, "fix"), (11, "pass")])
def test_small_groups_are_suppressed_below_eleven(n, want):
    assert statuses(engine.scope(ex("ready", smallest_group=n)))["privacy"] == want


@pytest.mark.parametrize("weeks,want", [(data.DATA_LAG_WEEKS - 1, "stop"), (data.DATA_LAG_WEEKS, "pass")])
def test_data_cannot_be_fresher_than_it_arrives(weeks, want):
    assert statuses(engine.scope(ex("ready", freshness_weeks=weeks)))["freshness"] == want


def test_missing_target_stops_and_missing_baseline_is_a_fix():
    assert statuses(engine.scope(ex("ready", target=None)))["metric"] == "stop"
    assert statuses(engine.scope(ex("ready", baseline=None)))["metric"] == "fix"


def test_patient_facing_without_review_stops():
    assert statuses(engine.scope(ex("ready", use="patient", human_review=False)))["review"] == "stop"


def test_plan_covers_the_whole_pilot():
    plan = engine.scope(ex("ready", weeks=8))["plan"]
    assert plan[0]["from"] == 1 and plan[-1]["to"] == 8
    assert all(b["from"] == a["to"] + 1 for a, b in zip(plan, plan[1:], strict=False))


def test_portfolio_health():
    got = {k: engine.health(e)["status"] for k, e in BY.items()}
    assert got == {"northwind": "At risk", "bluefen": "On track", "carrow": "Watch", "elmgate": "On track"}


def test_closing_work_and_meeting_the_sponsor_clears_the_risk():
    after = engine.health(BY["northwind"], done=["n2", "n3"], met=["northwind"])
    assert after["status"] != "At risk"
    assert not any("overdue" in r or "sponsor" in r for r in after["reasons"])


def test_renewal_and_growth_flags():
    assert engine.health(BY["northwind"])["renewal_flag"]
    assert not engine.health(BY["bluefen"])["renewal_flag"]
    assert engine.health(BY["bluefen"])["expansion"]


def test_weekly_note_says_what_is_late_and_what_is_next():
    text = engine.note(BY["northwind"])
    assert "First scored account list" in text and "Next step:" in text
