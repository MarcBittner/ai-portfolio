import pytest
from fastapi.testclient import TestClient

from platformops import iac, ops, pipeline
from platformops.api import app
from platformops.catalog import SERVICE_IDS

client = TestClient(app)


@pytest.mark.parametrize("sid", SERVICE_IDS)
def test_failing_test_stops_before_any_deploy(sid):
    r = pipeline.run(sid, "failing-test")
    assert r["outcome"] == "stopped before deploy"
    assert [s["status"] for s in r["stages"] if s["stage"] == "test"] == ["failed"]
    assert all(s["status"] == "skipped" for s in r["stages"][[x["stage"] for x in r["stages"]].index("test") + 1:])


@pytest.mark.parametrize("sid", SERVICE_IDS)
def test_bad_release_is_reversed_at_the_gate(sid):
    r = pipeline.run(sid, "bad-release")
    assert r["outcome"] == "rolled back"
    assert r["stages"][-1]["stage"] == "rollback"
    assert not any(s["stage"] == "promote" and s["status"] == "passed" for s in r["stages"])


def test_clean_release_promotes_and_workflow_has_rollback():
    assert pipeline.run("ingest-api", "clean")["outcome"] == "promoted"
    y = pipeline.workflow_yaml("ingest-api")
    assert "if: failure()" in y and "--no-traffic" in y


def test_hcl_is_reproducible_and_staging_is_smaller():
    assert iac.render_hcl("prod") == iac.render_hcl("prod")
    assert iac.fingerprint("prod") != iac.fingerprint("staging")
    assert "stg-ingest-api" in iac.render_hcl("staging")


def test_no_drift_is_empty_and_security_drift_is_high_risk():
    assert iac.report("none")["drift"] == []
    r = iac.report("security-slip")
    attrs = {d["attr"] for d in r["drift"] if d["risk"] == "high"}
    assert {"public_access_prevention", "point_in_time_recovery"} <= attrs


def test_apply_fixes_managed_drift_but_never_removes_unmanaged():
    left = iac.report("security-slip")["after_apply"]
    assert [d["resource"] for d in left] == ["google_storage_bucket.tmp-export-q3"]
    assert iac.report("console-hotfix")["after_apply"] == []


def test_quiet_hour_raises_nothing():
    r = ops.run("quiet")
    assert r["detected_at"] is None and not r["events"]


@pytest.mark.parametrize("key", ["etl-stalled", "bad-revision"])
def test_fixable_faults_heal_without_a_page(key):
    r = ops.run(key)
    assert r["self_healed"] and r["paged"] is None
    rule, fixed = r["rule"], r["fixed_series"]
    assert all(v <= rule["threshold"] for v in fixed[r["detected_at"] + 3:])


def test_unfixable_fault_escalates_past_the_absent_primary():
    r = ops.run("agent-quota")
    assert not r["self_healed"] and r["paged"] == "Platform on-call (secondary)"
    pages = [e["what"] for e in r["events"] if e["what"].startswith("Page")]
    assert pages == ["Page Platform on-call (primary)", "Page Platform on-call (secondary)"]


def test_coverage_flags_the_single_point_of_failure():
    gaps = {c["service"]: c["gaps"] for c in ops.coverage()}
    assert "only one person can deploy it" in gaps["field-app"] and gaps["ingest-api"] == []


def test_http_surface():
    assert client.get("/health").status_code == 200
    assert "<title>" in client.get("/").text
    assert client.get("/api/pipeline/ingest-api/run/clean").json()["outcome"] == "promoted"
    assert client.get("/api/pipeline/nope/run/clean").status_code == 404
    assert client.get("/api/iac/drift/nope").status_code == 404
    assert client.get("/api/iac/hcl/prod").text.startswith("resource ")
    assert client.get("/api/ops/run/nope").status_code == 404
