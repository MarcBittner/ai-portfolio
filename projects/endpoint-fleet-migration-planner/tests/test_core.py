from fleetmig import coexist, config, evaluate, osq, rollout
from fleetmig import diagnose as dg
from fleetmig.data import FLEET


def test_fleet_shape():
    assert len(FLEET) == 245
    assert {d["os"] for d in FLEET} == {"windows", "macos", "linux"}


def test_population_reconciles_denominator():
    p = dg.population()
    assert p["expected_devices"] == 240 and p["ghost_records"] == 5
    assert p["records_in_fleet_console"] - p["ghost_records"] < p["expected_devices"]
    assert p["enrolled"] == 209


def test_missing_data_is_not_healthy():
    states = {x["cause"]: x["state"] for x in map(dg.diagnose, FLEET)}
    assert states["expected_offline"] == "missing-expected"
    assert states["agent_stopped"] == "unhealthy"
    assert states["healthy"] == "healthy"


def test_hard_cases_all_right():
    r = evaluate.diagnosis()
    assert r["hard_right"] == r["hard_cases"] and r["accuracy"] >= 0.97


def test_evidence_resolves():
    d = next(x for x in FLEET if x["truth"] == "tls_inspection")
    for ref in dg.diagnose(d)["evidence"]:
        assert dg.resolve(d, ref)


def test_lint_blocks_platform_table_and_unbounded_file():
    bad = osq.lint({"query": "SELECT 1 FROM disk_encryption WHERE encrypted = 1;", "platforms": ["windows"], "interval": 3600, "resolution": "x"})
    assert not bad["ok"] and bad["issues"][0]["code"] == "platform-table"
    f = osq.lint({"query": "SELECT 1 FROM file;", "platforms": ["linux"], "interval": 14400, "resolution": "x"})
    assert any(i["code"] == "unbounded-file" for i in f["issues"])


def test_lint_rejects_writes_and_secrets():
    assert not osq.lint({"query": "DELETE FROM processes", "platforms": ["linux"], "interval": 3600})["ok"]
    assert any(i["code"] == "secret" for i in osq.lint({"query": "SELECT 1 FROM os_version WHERE name = 'enroll_secret'", "platforms": ["linux"], "interval": 3600})["issues"])


def test_dry_run_separates_cannot_evaluate_from_fail():
    r = osq.dry_run({"query": "SELECT 1 FROM disk_encryption WHERE encrypted = 1;", "platforms": ["windows", "macos"]})
    assert r["by_os"]["windows"]["cannot_evaluate"] > 0 and r["by_os"]["windows"]["fail"] == 0
    assert r["by_os"]["macos"]["pass"] > 0 and r["by_os"]["macos"]["no_data"] > 0


def test_dry_run_windows_native_query_answers():
    r = osq.dry_run({"query": "SELECT 1 FROM bitlocker_info WHERE protection_status = 1;", "platforms": ["windows"]})
    assert r["by_os"]["windows"]["pass"] > 50 and r["by_os"]["windows"]["cannot_evaluate"] == 0


def test_pr_blocked_and_committed_clean():
    pr = config.pull_request()
    assert not pr["merge_allowed"]
    assert [f["ok"] for f in pr["files"]] == [True, False, False]
    assert all(osq.lint(p)["ok"] for p in config.COMMITTED)


def test_drift_finds_three_kinds_and_plans_recovery():
    d = config.drift()
    assert {i["kind"] for i in d["items"]} == {"changed", "missing", "extra"}
    assert not d["in_sync"] and d["recovery_checked"]
    assert config.drift(config.COMMITTED)["in_sync"]


def test_pilot_covers_every_cohort():
    ws = rollout.waves()
    assert {rollout.cohort_key(d) for d in ws[0]} == {rollout.cohort_key(d) for d in rollout.in_scope()}
    assert sum(len(w) for w in ws) == len(rollout.in_scope())
    assert len({d["id"] for w in ws for d in w}) == len(rollout.in_scope())


def test_rollout_story():
    s = rollout.run_all()
    assert s[0]["verdict"] == "PROMOTE" and s[0]["new_findings"]
    assert s[1]["verdict"] == "PAUSE" and s[1]["new_findings"] == ["mdm_conflict"] and s[1]["after_fixes"] == "PROMOTE"
    assert all(x["after_fixes"] == "PROMOTE" for x in s)
    assert any(r["employee_impact"] for r in s[1]["recovery"])


def test_coexistence_conflicts():
    m = coexist.matrix()
    assert m["conflicts"] == 2


def test_eval_gate_all_pass():
    assert all(evaluate.report()["gate"].values())
