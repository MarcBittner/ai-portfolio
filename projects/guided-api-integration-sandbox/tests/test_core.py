from integration_sandbox import evaluate
from integration_sandbox.data import SECRET, WORKERS
from integration_sandbox.diagnose import diagnose, validate_log
from integration_sandbox.hris import map_worker
from integration_sandbox.sandbox import Store
from integration_sandbox.signing import sign, verify


def codes(run):
    return {f["code"] for f in diagnose(run.deliveries)["findings"]}


def test_signature_roundtrip_and_tamper():
    h = sign(SECRET, 100, "{}")
    assert verify(SECRET, h, "{}", 100) == (True, "ok")
    assert verify(SECRET, h, "{ }", 100)[1] == "signature mismatch"
    assert verify(SECRET, h, "{}", 1000)[1] == "timestamp outside tolerance"
    assert verify(SECRET, "junk", "{}", 100)[0] is False


def test_mapper_rules():
    assert map_worker(WORKERS["ana"])["ok"]
    assert [i["code"] for i in map_worker(WORKERS["cho"])["issues"]] == ["work_email_only"]
    dee = map_worker(WORKERS["dee"])
    assert dee["ok"] and dee["payload"]["dob"] == "1992-07-30"
    assert map_worker(WORKERS["eli"])["payload"] is None
    assert map_worker(WORKERS["fay"])["issues"][0]["severity"] == "escalate"
    assert map_worker(WORKERS["ana"], ["healthcare_plus"])["issues"][0]["code"] == "package_not_enabled"


def test_healthy_run_has_no_findings():
    r = Store().run("rideco", "healthy")
    assert r.customer_view == {k: {"status": "complete", "completions": 1} for k in r.platform}
    assert diagnose(r.deliveries)["verdict"] == "healthy"


def test_stale_secret_dead_letters_and_escalates():
    r = Store().run("rideco", "stale_secret")
    assert codes(r) == {"stale_secret", "dead_letter"}
    assert diagnose(r.deliveries)["escalate"]
    assert r.customer_view == {}


def test_slow_receiver_duplicates():
    r = Store().run("stafflink", "slow_receiver")
    assert codes(r) == {"duplicate_side_effect"}
    assert any(m["kind"] == "duplicate_completion" for m in r.summary()["mismatches"])


def test_late_retry_leaves_stale_status():
    r = Store().run("rideco", "late_retry")
    assert codes(r) == {"out_of_order"}
    assert r.customer_view["rpt_001"]["status"] == "processing" and r.platform["rpt_001"]["status"] == "complete"


def test_rejected_workers_never_reach_the_api():
    r = Store().run("careworks", "healthy")
    assert [x["worker"] for x in r.rejected] == ["ana"] and len(r.accepted) == 1


def test_sql_console_is_read_only():
    r = Store().run("rideco", "healthy")
    assert r.query("SELECT COUNT(*) FROM events")["rows"] == [(6,)]
    for bad in ("DELETE FROM events", "SELECT 1; DROP TABLE events", "WITH RECURSIVE c(x) AS (SELECT 1) SELECT * FROM c"):
        try:
            r.query(bad)
        except ValueError:
            continue
        raise AssertionError(bad)
    assert r.query("SELECT COUNT(*) FROM events")["rows"] == [(6,)]


def test_log_validation():
    for bad in ("x", [{}], [{"a": 1}] * 300):
        try:
            validate_log(bad)
        except ValueError:
            continue
        raise AssertionError(bad)


def test_eval_gate_passes():
    res = evaluate.run()
    assert res["gate"]["pass"], res["wrong"]
