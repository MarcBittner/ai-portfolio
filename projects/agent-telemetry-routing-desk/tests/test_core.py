from agent_telemetry import core, data


def test_broken_runs_found_and_complete_runs_clean():
    runs = data.runs()
    res = [core.analyse_trace(r) for r in runs]
    assert sum(not r["complete"] for r in res) == 4
    ok = next(r for r, a in zip(runs, res) if a["complete"])
    assert core.analyse_trace(ok)["identity_followed"]


def test_break_names_the_service():
    bad = next(r for r in data.runs() if not core.analyse_trace(r)["complete"])
    assert core.analyse_trace(bad)["breaks"][0]["service"] == "mcp-repo"


def test_tuned_policy_cheaper_and_keeps_audit():
    ev = data.events()
    base = core.route(ev, core.DEFAULT_POLICY)
    tuned = core.route(ev, core.TUNED_POLICY)
    assert tuned["siem_usd_per_month"] < base["siem_usd_per_month"] / 2
    assert tuned["ok"] and base["ok"]


def test_audit_local_policy_flagged():
    assert not core.route(data.events(), core.AUDIT_LOCAL)["ok"]


def test_bad_policy_rejected():
    for bad in ([], [{"dest": "x"}], [{"match": {"host": "a"}, "dest": "siem"}]):
        try:
            core.route(data.events(), bad)
        except core.PolicyError:
            continue
        raise AssertionError(bad)


def test_three_alerts_fire():
    assert {f["alert"] for f in core.evaluate_alerts(data.nodes())} == {
        "NodeNotReady", "NodeMemoryPressure", "ContainerCPUThrottling"}


def test_boundary_flags_commercial_endpoint():
    bad = [e for e in core.check_boundary(data.EXPORTERS) if not e["ok"]]
    assert len(bad) == 1 and "agent-runtime" in bad[0]["name"]
