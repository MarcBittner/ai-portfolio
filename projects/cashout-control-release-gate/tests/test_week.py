import pytest

from releasegate import sample, week
from releasegate.dataset import seconds
from releasegate.evidence import Assumptions, evaluate
from releasegate.rules import with_rule
from releasegate.suggest import find

LIVE = sample.FIRST_POLICY
A = Assumptions()


@pytest.fixture(scope="module")
def passing():
    from releasegate.rules import Rule
    idea = find(sample.history(30), LIVE, sample.PROPOSALS[0]["rule"], A)["ideas"][0]
    return Rule(**idea["rule"])


def test_busiest_day_is_a_rolling_24_hours():
    at = [seconds(sample.START) + h * 3600 for h in (0, 20, 23, 25, 60)]
    assert week.busiest_day(at) == 3


def test_broken_phone_ids_take_the_rule_out_and_free_only_the_broken_ones(passing):
    policy = with_rule(LIVE, passing)
    alarm = week.run(policy, "fault")["alarm"]
    assert (alarm["kind"], alarm["rule_id"], alarm["signal"]["signal"]) == ("fault", "R4", "networks_on_device")
    assert alarm["hits"] == alarm["limit"] + 1
    freed = [h for h in alarm["held"] if h["release"]]
    assert freed and all(h["phone"] == "D00000" for h in freed)
    assert any(h["phone"] != "D00000" for h in alarm["held"])
    assert alarm["release_amount"] == pytest.approx(sum(h["amount"] for h in freed))


def test_the_fix_does_not_open_a_door_for_bigger_farms_and_survives_the_same_week(passing):
    from releasegate.rules import Rule
    fixed = Rule(**week.run(with_rule(LIVE, passing), "fault")["alarm"]["fix"])
    assert not any(c.signal == "accounts_on_device" and c.op == "<=" for c in fixed.conditions)
    policy = with_rule(LIVE, fixed)
    assert evaluate(sample.history(30), LIVE, policy, A, fixed)["verdict"] == "ship"
    assert week.run(policy, "fault")["alarm"] is None


def test_the_same_spike_from_a_real_ring_keeps_the_rule(passing):
    alarm = week.run(with_rule(LIVE, passing), "attack")["alarm"]
    assert alarm["kind"] == "attack" and alarm["fix"] is None and alarm["release_count"] == 0


@pytest.mark.parametrize("scenario", sample.SCENARIOS)
def test_the_rules_live_today_raise_no_false_alarm(scenario):
    assert week.run(LIVE, scenario)["alarm"] is None


def test_a_quiet_week_is_quiet(passing):
    assert week.run(with_rule(LIVE, passing), "quiet")["alarm"] is None


def test_a_bigger_farm_cannot_switch_off_the_rule_that_hunts_it(passing, monkeypatch):
    """88 accounts on one phone is out of range too, but only on the signal the rule catches farms with."""
    small = sample._attack

    def farm(rng):
        return [(day, fraud, {**v, "device_id": "DZ0", "account_id": v["account_id"] + side})
                for side in "ab" for day, fraud, v in small(rng)]

    monkeypatch.setattr(sample, "_attack", farm)
    sample.week.cache_clear()
    try:
        alarm = week.run(with_rule(LIVE, passing), "attack")["alarm"]
    finally:
        sample.week.cache_clear()
    assert (alarm["kind"], alarm["release_count"], alarm["fix"]) == ("attack", 0, None)
    assert alarm["signal"]["signal"] == "accounts_on_device"
