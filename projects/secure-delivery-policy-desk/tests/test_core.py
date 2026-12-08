from deliverydesk import autofix, data, metrics, policy, secretscan
from deliverydesk.evaluate import run
from deliverydesk.exceptions import Registry


def test_eval_gate():
    r = run()
    assert r["gate_pass"], r
    assert r["secret_scan"]["scanner"]["precision"] == 1.0
    assert r["secret_scan"]["naive_long_string_regex"]["precision"] < 0.7


def test_promote_sast_needs_tuning_then_passes():
    a = policy.promote("sast", "block")
    assert a["verdict"] == "stay and tune"
    assert a["after"]["noisiest_rules"][0][0] == "sast/hardcoded-test-token"
    assert policy.promote("sast", "block", suppress=frozenset({"hardcoded-test-token"}))["verdict"] == "promote"


def test_relaxing_is_always_ok():
    assert policy.promote("secrets", "report-only")["verdict"] == "ok to relax"


def test_report_only_never_blocks():
    f = {"check": "iac", "severity": "critical", "exploitable": True, "exposure": "internet", "compensating": []}
    assert policy.decide(f, {**data.MODES, "iac": "report-only"})["action"] == "report"


def test_masked_values_never_leave_the_scanner():
    for f in secretscan.scan_diff(secretscan.SAMPLE_DIFF):
        assert "AKIAJ7QP2LM9XD4RT6WZ" not in str(f)
        assert "ghp_9fK2" not in str(f) or f["masked"].startswith("ghp_")
        assert f["masked"].endswith("******")


def test_exception_expiry_returns_finding_to_enforcement():
    reg = Registry()
    assert [e["id"] for e in reg.expired()] == ["EX-3"]
    assert "EX-3" not in {e["id"] for e in reg.active()}


def test_repeated_exceptions_become_one_policy_pr():
    rep = Registry().repeated()
    assert len(rep) == 1 and rep[0]["rule"] == "hardcoded-test-token" and rep[0]["count"] == 3
    assert "review_by" in rep[0]["pr"]["diff"]


def test_critical_is_never_self_service():
    r = Registry().request(dict(finding="F-104", owner="maya@example.test", reason="x" * 50, expiry="2026-12-10"))
    assert r["status"] == "escalated"


def test_audit_log_records_every_request():
    reg = Registry()
    n = len(reg.audit)
    reg.request(dict(finding="F-108", owner="bad", reason="", expiry=""))
    assert len(reg.audit) == n + 1 and "rejected" in reg.audit[-1]["event"]


def test_fix_reproduces_and_major_is_flagged():
    api = autofix.propose("api", "ADV-2026-0412")
    assert api["repro"]["vulnerable"] and api["repro"]["reachable"] and api["proposal"]["bump"] == "patch" and not api["violations"]
    assert autofix.propose("worker", "ADV-2026-0377")["proposal"]["bump"] == "major"
    assert "assert" in api["proposal"]["regression_test"]


def test_not_vulnerable_no_proposal():
    assert autofix.propose("web-app" if "web-app" in data.LOCKFILES else "api", "ADV-2026-0501")["proposal"] is None


def test_metrics_keep_mitigated_apart_from_fixed():
    m = metrics.delivery_metrics()
    assert m["counts"]["mitigated"] == 2 and m["counts"]["fixed"] == 4
    assert {x["id"] for x in m["mitigated_not_fixed"]} == {"F-103", "F-106"}
    assert m["bypasses"]["without_exception"] == 2
    assert 0 < m["coverage"]["pct"] < 100
