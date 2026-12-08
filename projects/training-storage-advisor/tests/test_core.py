import pytest

from storage_advisor import advise, data, sim


@pytest.fixture
def env():
    return data.seed_env()


def test_retention_counts_exact():
    c = {"size_tb": 0.84, "interval_min": 60, "run_hours": 96, "policy": None}
    assert sim.ckpt_count(c) == 96
    assert len(sim.retained_indices(96, None)) == 96
    kept = sim.retained_indices(96, {"keep_last": 3, "keep_every": 6, "keep_final": True})
    assert kept == [*range(6, 91, 6), 94, 95, 96]
    assert len(kept) == 18


def test_retention_always_keeps_final():
    assert 10 in sim.retained_indices(10, {"keep_last": 0, "keep_every": 0, "keep_final": True})
    assert sim.retained_indices(10, {"keep_last": 0, "keep_every": 0, "keep_final": False}) == []


def test_slope_exact_on_linear_history():
    assert sim.slope([5 + 2.4 * i for i in range(30)]) == 2.4


def test_seed_used_and_forecast(env):
    assert sim.used_tb(env, "vast") == 318.6
    assert sim.used_tb(env, "ceph") == pytest.approx(64 + 80.64)
    f = sim.forecast(env, "vast")
    assert f["daily_tb"] == 2.4
    assert f["days_to_95"] == 33.5


def test_seed_throughput_numbers(env):
    t = sim.throughput(env)
    assert t["datasets"]["web-text-v3"]["stall"] == pytest.approx(1 - 12 / 38, abs=1e-4)
    assert t["datasets"]["web-text-v3"]["limit"] == "bandwidth"
    assert t["datasets"]["img-crops-224"]["limit"] == "metadata"
    assert t["datasets"]["img-crops-224"]["delivered"] == 12.0
    assert t["jobs"]["pretrain-llm-a"]["idle_usd_day"] == pytest.approx(512 * 24 * 2.2 * (1 - 12 / 38), abs=0.01)
    assert t["datasets"]["tokenized-shards-v7"]["stall"] == 0.0
    assert sim.summary(env)["idle_usd_day"] == 20032.24


def test_five_seeded_findings_match_key(env):
    got = {(f["kind"], f["target"]) for f in advise.findings(env)}
    assert got == {
        ("promote_starved", "web-text-v3"), ("repack_small_files", "img-crops-224"),
        ("retention", "pretrain-llm-a"), ("demote_cold", "eval-archive-2025"),
        ("expand_capacity", "vast"),
    }


def test_cost_numbers_exact(env):
    by = {f["kind"]: f for f in advise.findings(env)}
    assert by["demote_cold"]["impact_usd_month"] == 48 * (40 - 2.5)
    assert by["retention"]["impact_usd_month"] == pytest.approx((80.64 - 15.12) * 8)
    assert by["promote_starved"]["after"]["storage_usd_month"] - by["promote_starved"]["before"]["storage_usd_month"] == pytest.approx(64 * 32)
    assert by["expand_capacity"]["id"] == "expand:vast:100"


def test_oversized_change_is_blocked_and_wave_offered(env):
    f = next(x for x in advise.findings(env) if x["kind"] == "promote_starved")
    rules = {c["rule"]: c["ok"] for c in f["blast"]["checks"]}
    assert f["blast"]["blocked"] and rules == {"change size": False, "destination headroom": False}
    assert f["alternative"]["id"] == "promote:web-text-v3:32:vast"
    assert not f["alternative"]["blast"]["blocked"]


def test_demotion_unblocks_headroom_and_clears_capacity_finding(env):
    e2 = sim.apply_change(env, "demote:eval-archive-2025")
    kinds = {f["kind"] for f in advise.findings(e2)}
    assert "expand_capacity" not in kinds
    f = next(x for x in advise.findings(e2) if x["kind"] == "promote_starved")
    assert {c["rule"]: c["ok"] for c in f["blast"]["checks"]}["destination headroom"]


def test_second_wave_blocked_until_headroom(env):
    e1 = sim.apply_change(env, "promote:web-text-v3:32:vast")
    f = next(x for x in advise.findings(e1) if x["kind"] == "promote_starved")
    assert f["id"] == "promote:web-text-v3:32:vast" and f["blast"]["blocked"]
    e2 = sim.apply_change(sim.apply_change(env, "demote:eval-archive-2025"), "promote:web-text-v3:32:vast")
    f2 = next(x for x in advise.findings(e2) if x["kind"] == "promote_starved")
    assert not f2["blast"]["blocked"]


def test_demote_refuses_dataset_with_reader(env):
    assert advise.blast(env, "demote:code-corpus-v2")["blocked"]


def test_converges_to_no_findings(env):
    end, steps = advise.converge(env)
    assert advise.findings(end) == []
    assert steps[0].startswith("promote:web-text-v3:32")
    assert advise.metrics(end)["idle_usd_day"] < advise.metrics(env)["idle_usd_day"] / 5


def test_healthy_cluster_has_no_findings(env):
    end, _ = advise.converge(env)
    assert advise.converge(end)[1] == []


def test_policy_simulator_matches_recommendation(env):
    c = env["checkpoints"][0]
    rec = sim.simulate_policy(env, c, sim.optimal_policy(c))
    assert rec["retained"] == 18 and rec["retained_tb"] == 15.12 and rec["worst_milestone_gap_h"] == 6.0
    assert sim.simulate_policy(env, c, None)["retained_tb"] == 80.64
    assert rec["overhead"]["write_s"] == 140.0
