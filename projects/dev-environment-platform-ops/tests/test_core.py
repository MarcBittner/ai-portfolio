import pytest

from platform_ops import advise, data, diagnose, sim


def test_seed_metrics_exact():
    m = sim.metrics(data.seed_env())
    assert (m["drifted"], m["failed_week"], m["support_days"], m["static_keys"], m["unsigned"]) == (18, 58, 38, 2, 14)
    assert m["idle_usd_month"] == pytest.approx(3024 + 22 * 3 * 0.19 * 30 + 10 * 2.5 * 0.11 * 30 + 4 * 6 * 0.12 * 30)


def test_five_findings_in_urgency_order():
    f = advise.findings(data.seed_env())
    assert [x["kind"] for x in f] == ["k8s_upgrade", "release_hardening", "provision_failures",
                                      "template_drift", "idle_workspaces"]


def test_idle_savings_are_exact():
    env = data.seed_env()
    assert sim.idle_usd_month(env, "data-science") == 3024.0
    assert sim.idle_usd_month(env, "data-science", 4) == 864.0


def test_oversized_rebuild_is_blocked_with_waves():
    f = next(x for x in advise.findings(data.seed_env()) if x["kind"] == "template_drift")
    assert f["blast"]["blocked"] and "limit 12" in f["blast"]["checks"][0]["detail"]
    assert f["alternative"]["id"] == "reconcile:go-backend:9" and not f["alternative"]["blast"]["blocked"]


def test_upgrade_blocked_by_addon_then_unblocked():
    env = data.seed_env()
    up = next(x for x in advise.findings(env) if x["kind"] == "k8s_upgrade")
    assert up["blast"]["blocked"] and "vpc-cni 1.15.0 needs 1.18.0" in up["blast"]["checks"][1]["detail"]
    env = sim.apply_change(env, up["alternative"]["id"])
    up = next(x for x in advise.findings(env) if x["kind"] == "k8s_upgrade")
    assert up["blast"]["blocked"] and up["alternative"]["id"].startswith("addon:cluster-autoscaler")
    env = sim.apply_change(env, up["alternative"]["id"])
    up = next(x for x in advise.findings(env) if x["kind"] == "k8s_upgrade")
    assert not up["blast"]["blocked"]
    assert sim.metrics(sim.apply_change(env, up["id"]))["support_days"] == 390


def test_converge_clears_everything():
    end, steps = advise.converge(data.seed_env())
    assert advise.findings(end) == [] and len(steps) == 8


def test_version_skew_check():
    env = data.seed_env()
    assert not advise.blast(env, "upgrade:1.31")["checks"][0]["ok"]


def test_plan_replacing_a_volume_is_flagged():
    p = diagnose.parse_plan(diagnose.SAMPLES["go-07"]["plan"])
    assert (p["add"], p["change"], p["destroy"]) == (1, 1, 1)
    assert p["stateful_replace"] == ["kubernetes_persistent_volume_claim.home"]


@pytest.mark.parametrize("key,cause", [("ds-03", "image_pull_rate_limit"), ("go-07", "plan_replaces_volume"),
                                       ("agt-02", "oom_killed")])
def test_samples_diagnosed(key, cause):
    s = diagnose.SAMPLES[key]
    d = diagnose.diagnose(s["logs"], s["plan"])
    assert d["cause"] == cause and d["fix"]
    if key == "ds-03":
        assert [e["line"] for e in d["evidence"]] == [3, 5, 6]


def test_benign_warnings_give_no_cause():
    d = diagnose.diagnose("WARN retrying request\nkubelet: memory usage 310Mi, no OOM events\n# toomanyrequests note")
    assert d["cause"] is None and d["evidence"] == []
