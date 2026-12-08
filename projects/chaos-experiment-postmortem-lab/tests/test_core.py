import pytest

from chaoslab import evaluate, lab, llm, manifest, postmortem, sim


def test_baseline_is_healthy():
    b = sim.solve(sim.topology())
    assert b["error_pct"] == 0 and b["p99_ms"] < sim.HYP_P99_MS and b["util_max"] < 0.5


def test_optional_cache_loss_causes_retry_storm():
    r = lab.run("pod_kill-session-cache")
    assert not r["held"] and r["retry_storm"] and r["during"]["util_max"] > 1


def test_breaker_removes_the_storm_but_costs_latency():
    r = lab.run("pod_kill-session-cache", ["breaker_session_cache"])
    assert r["held"] and not r["retry_storm"] and r["during"]["p99_ms"] > r["baseline"]["p99_ms"]


def test_partition_needs_two_fixes():
    one = lab.run("partition-onprem-link", ["cloud_read_replica"])
    assert not one["held"] and [s["id"] for s in one["suggested_fixes"]] == ["hsm_second_replica"]
    assert lab.run("partition-onprem-link", ["cloud_read_replica", "hsm_second_replica"])["held"]


def test_guard_stops_the_fault_and_saves_budget():
    g, ng = lab.run("partition-onprem-link"), lab.run("partition-onprem-link", guard=False)
    assert g["aborted_at_min"] == sim.FAULT_START + sim.GUARD_MINUTES and ng["aborted_at_min"] is None
    assert g["budget_spent_pct"] < ng["budget_spent_without_guard_pct"] == ng["budget_spent_pct"]


def test_held_experiment_spends_nothing_and_suggests_nothing():
    r = lab.run("pod_kill-vault-api")
    assert r["held"] and r["budget_spent_pct"] == 0 and r["suggested_fixes"] == []


def test_latency_only_violation_has_no_automatic_fix():
    r = lab.run("latency-credential-store-100")
    assert not r["held"] and r["during"]["error_pct"] == 0 and r["suggested_fixes"] == []


def test_ranking_puts_violations_first_by_budget():
    rows = lab.ranked()
    assert [r["held"] for r in rows] == sorted(r["held"] for r in rows)
    burned = [r["budget_spent_pct"] for r in rows if not r["held"]]
    assert burned == sorted(burned, reverse=True)


def test_unknown_ids_raise():
    with pytest.raises(KeyError):
        lab.run("nope")
    with pytest.raises(KeyError):
        lab.parse_fixes("nope")


def test_manifest_has_hypothesis_and_abort_rule():
    for f in sim.candidates(sim.topology()):
        m = manifest.render(f)
        assert f"name: {f.id}" in m and "ChaosAbortFastBurn" in m and "hypothesis" in m


def test_postmortem_is_blameless_and_names_factors():
    r = lab.run("pod_kill-session-cache")
    p = postmortem.draft(r, lab.topo_with([]), [s["text"] for s in r["suggested_fixes"]])
    assert p["blameless_checked"] and any("circuit breaker" in x for x in p["contributing_factors"]) and p["action_items"]
    assert not postmortem.blameless("this was the careless fault of the operator")


def test_grounding_rejects_invented_numbers_and_blame():
    facts = "Experiment x. success 61.8% and p99 800 ms."
    assert llm.grounded("Success fell to 61.8% and p99 hit 800 ms.", facts)
    assert not llm.grounded("Success fell to 40%.", facts)
    assert not llm.grounded("Someone was careless.", facts)


def test_eval_passes():
    r = evaluate.run()
    assert r["passed"] == r["total"]
