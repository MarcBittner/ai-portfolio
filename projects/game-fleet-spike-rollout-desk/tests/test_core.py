import pytest

from gamefleet import sim, tune
from gamefleet.incidents import BY_ID, INCIDENTS, offline_triage, verify
from gamefleet.runbook import build


def test_validate_rejects_out_of_range_and_unknown():
    pol, errs = sim.validate({"target_util": 2, "bogus": 1, "scale_in": "yolo"})
    assert pol is None and len(errs) == 3
    pol, errs = sim.validate({"min_pods": 500, "max_pods": 100})
    assert pol is None


def test_validate_accepts_partial():
    pol, errs = sim.validate({"target_util": 0.6})
    assert not errs and pol.target_util == 0.6 and pol.drain_deadline_min == sim.Policy().drain_deadline_min


@pytest.mark.parametrize("scenario", list(sim.SCENARIOS))
def test_naive_kills_games_default_does_not(scenario):
    n = sim.run(scenario, sim.NAIVE)
    d = sim.run(scenario, sim.Policy())
    assert n["metrics"]["games_killed"] > 0 and not n["pass"]
    assert d["metrics"]["games_killed"] == 0 and d["pass"]


def test_deterministic():
    assert sim.run("viral", sim.Policy())["metrics"] == sim.run("viral", sim.Policy())["metrics"]


def test_short_drain_deadline_kills_games():
    r = sim.run("steady", sim.Policy(drain_deadline_min=5))
    assert r["metrics"]["games_killed"] > 0 and not r["pass"]


def test_slow_scale_up_turns_players_away_in_a_spike():
    r = sim.run("viral", sim.Policy(scale_up_step_pct=5, headroom_pct=0, target_util=0.9))
    assert not r["pass"] and (r["metrics"]["players_turned_away"] > 0 or r["metrics"]["waited_over_1min_pct"] > 1)


def test_rollout_replaces_every_old_pod():
    r = sim.run("steady", sim.Policy())
    assert r["metrics"]["rollout_finished"] and r["metrics"]["rollout_finished_min"] > sim.ROLLOUT_AT
    assert not sim.run("steady", sim.Policy(), rollout=False)["metrics"]["rollout_finished_min"]


def test_tuner_finds_cheapest_passing_policy():
    t = tune.best("viral")
    assert t["found"] and t["result"]["pass"]
    assert t["result"]["metrics"]["pod_minutes"] <= sim.run("viral", sim.Policy())["metrics"]["pod_minutes"]


def test_incident_verify_rejects_invented_ids_and_flags_wrong_evidence():
    inc = BY_ID["pg-slots"]
    assert not verify(inc, "ROOT CAUSE: x [l9]")["valid"]
    assert not verify(inc, "ROOT CAUSE: x")["valid"]
    ok = verify(inc, "ROOT CAUSE: x [d1] [e1]")
    assert ok["valid"] and not ok["agrees"]
    assert verify(inc, "ROOT CAUSE: x [l1] [m2]")["agrees"]


@pytest.mark.parametrize("inc", INCIDENTS, ids=lambda i: i["id"])
def test_offline_triage_cites_decisive_evidence(inc):
    off = offline_triage(inc)
    v = verify(inc, off["text"])
    assert v["valid"] and v["agrees"]
    assert not any(not e["decisive"] and e["id"] in off["cites"] for e in inc["evidence"])


def test_runbook_is_structured_and_states_failure():
    r = sim.run("steady", sim.NAIVE)
    text = build("steady", sim.NAIVE, r)
    assert "verified_by: simulator (FAIL)" in text and "failures:" in text and "rollback:" in text
