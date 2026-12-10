import pytest

from alert_desk import evaluate, planner, sim


@pytest.mark.parametrize("sid", list(sim.SCENARIOS))
def test_recommends_the_smallest_expected_fix(sid):
    rec = planner.recommend(sid)
    assert rec["met"]
    assert set(rec["plan"]["changes"]) == sim.SCENARIOS[sid].expected


def test_backlog_starves_the_alert_without_a_priority_lane():
    assert sim.summary(sim.run("newsletter"))["on_time_pct"] < 50
    assert sim.summary(sim.run("newsletter", frozenset({"priority_lane"})))["meets_slo"]


def test_queue_depth_counts_the_alert_while_it_waits_behind_the_backlog():
    stuck = sim.run("newsletter").depth
    assert stuck[0][0] == sim.FAMILIES and stuck[-1] == (0, 0)
    assert sim.run("newsletter", frozenset({"priority_lane"})).depth[30][0] == 0


def test_more_workers_do_not_fix_a_slow_carrier():
    assert not sim.summary(sim.run("carrier", frozenset({"more_workers"})))["meets_slo"]


def test_never_sends_on_a_channel_without_consent():
    for sid in sim.SCENARIOS:
        res = sim.run(sid, frozenset(sim.CHANGES))
        assert res.consent_breaks == 0
        for f, log in zip(sim.families(1), res.log, strict=True):
            assert {c for _, c, _ in log} <= set(f.allowed)


def test_a_family_is_delivered_once():
    res = sim.run("app_outage", frozenset({"channel_fallback"}))
    assert all(sum(w == "delivered" for _, _, w in log) <= 1 for log in res.log)


def test_every_family_is_counted_exactly_once():
    s = sim.summary(sim.run("bad_morning"))
    assert s["on_time"] + s["late"] + s["missed"] + s["call"] == sim.FAMILIES


def test_judge_rejects_a_plan_that_misses_and_flags_an_oversized_one():
    assert planner.judge("carrier", ["more_workers"])["verdict"] == "rejected"
    big = planner.judge("carrier", list(sim.CHANGES))
    assert big["verdict"] == "works, but more than needed"
    assert planner.judge("carrier", ["backup_carrier"])["verdict"] == "accepted"


def test_eval_gate_passes():
    assert evaluate.run_eval()["passed"]
