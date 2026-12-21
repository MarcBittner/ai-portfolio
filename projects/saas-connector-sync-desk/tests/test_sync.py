import pytest

from scsd import posture, sync, troubleshoot


def res(c, s, p):
    return sync.execute(c, s, p)


def test_clean_run_both_policies_consistent():
    for p in ("naive", "resilient"):
        r = res("drive", "clean", p)
        assert r["final"] == "complete" and r["reconciliation"]["consistent"] and r["calls"] == 5


def test_naive_fails_under_rate_limit_resilient_finishes():
    n, r = res("drive", "rate-limited", "naive"), res("drive", "rate-limited", "resilient")
    assert n["final"] == "failed" and n["reconciliation"]["coverage_pct"] < 100
    assert r["final"] == "complete" and r["reconciliation"]["consistent"]


def test_resilient_waits_at_least_retry_after():
    r = res("drive", "rate-limited", "resilient")
    retry = next(e for e in r["events"] if e["kind"] == "retry")
    assert "Retry-After" in retry["note"] and r["runs"][0]["waited_s"] >= 9.0 and r["runs"][0]["elapsed_s"] >= 10.0


def test_flaky_503_is_retried():
    r = res("directory", "flaky", "resilient")
    assert r["final"] == "complete" and any(e["status"] == 503 for e in r["events"])


def test_token_refreshed_once():
    r = res("apps", "token-expiry", "resilient")
    assert r["final"] == "complete" and sum(e["kind"] == "refresh" for e in r["events"]) == 1
    assert res("apps", "token-expiry", "naive")["final"] == "failed"


def test_crash_replay_is_idempotent_and_naive_duplicates():
    r = res("drive", "crash", "resilient")
    rec = r["reconciliation"]
    assert rec["consistent"] and rec["duplicate_rows"] == 0
    assert any(e["kind"] == "replay" and "25 duplicate rows skipped" in e["note"] for e in r["events"])
    n = res("drive", "crash", "naive")["reconciliation"]
    assert n["duplicate_rows"] == 75 and not n["consistent"]


def test_resume_does_not_refetch_checkpointed_pages():
    r = res("drive", "crash", "resilient")
    assert r["calls"] == 6


def test_schema_drift_not_retried_checkpoint_kept():
    r = res("drive", "drift", "resilient")
    assert r["final"] == "failed" and r["calls"] == 3 and r["reconciliation"]["coverage_pct"] == 42
    assert not any(e["kind"] == "retry" for e in r["events"])


def test_diagnosis_names_cause_and_owner():
    ids = {d["id"] for d in troubleshoot.diagnose(res("drive", "rate-limited", "naive"))}
    assert "D-RATE" in ids and "D-COVER" in ids
    d = troubleshoot.diagnose(res("drive", "drift", "resilient"))
    assert d[0]["id"] == "D-SCHEMA" and d[0]["owner"] == "Partner engineering"
    assert {x["id"] for x in troubleshoot.diagnose(res("drive", "crash", "naive"))} >= {"D-IDEMP", "D-CKPT"}
    assert troubleshoot.diagnose(res("drive", "rate-limited", "resilient")) == []


def test_posture_marks_partial_view():
    r = res("directory", "drift", "resilient")
    p = posture.evaluate("directory", r.pop("store"), 100)
    assert not p["complete"] and "Partial view" in p["caveat"]
    full = res("directory", "clean", "resilient")
    pf = posture.evaluate("directory", full.pop("store"), 100)
    assert pf["complete"] and pf["caveat"] == "" and pf["counts"]["critical"] >= 1
    assert pf["findings"][0]["severity"] == "critical"


def test_slo_budget():
    assert troubleshoot.slo([])["state"] in ("healthy", "at risk")
    s = troubleshoot.slo([{"final": "failed"}] * 5)
    assert s["state"] == "exhausted" and s["error_budget_left"] < 0
    assert troubleshoot.slo([{"final": "complete"}] * 5)["failed"] == 2


@pytest.mark.parametrize("c", ["drive", "directory", "apps"])
def test_every_connector_resilient_clean_under_limit(c):
    assert res(c, "rate-limited", "resilient")["reconciliation"]["consistent"]
