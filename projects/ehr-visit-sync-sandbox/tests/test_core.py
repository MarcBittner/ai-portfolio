from ehr_sync import evaluate
from ehr_sync.data import RECORDS, SECRET
from ehr_sync.diagnose import diagnose, validate_log
from ehr_sync.ehr import map_visit, npi_valid
from ehr_sync.sandbox import Store
from ehr_sync.signing import sign, verify


def codes(run):
    return {f["code"] for f in diagnose(run.deliveries)["findings"]}


def test_signature_roundtrip_and_tamper():
    h = sign(SECRET, 100, "{}")
    assert verify(SECRET, h, "{}", 100) == (True, "ok")
    assert verify(SECRET, h, "{ }", 100)[1] == "signature mismatch"
    assert verify(SECRET, h, "{}", 1000)[1] == "timestamp outside tolerance"
    assert verify(SECRET, "junk", "{}", 100)[0] is False


def test_npi_check_digit():
    assert npi_valid("1234567893") and not npi_valid("1234567890") and not npi_valid("abc")


def test_mapper_rules():
    ana = map_visit(RECORDS["ana"])
    assert ana["ok"] and ana["payload"]["start_utc"] == "2026-12-14T17:00:00Z" and ana["payload"]["duration_min"] == 60
    cho = map_visit(RECORDS["cho"])
    assert cho["ok"] and cho["issues"][0]["code"] == "naive_time" and cho["payload"]["start_utc"] == "2026-12-15T17:00:00Z"
    assert [i["code"] for i in map_visit(RECORDS["dee"])["issues"]] == ["missing_patient"]
    assert [i["code"] for i in map_visit(RECORDS["eli"])["issues"]] == ["bad_npi"]
    assert map_visit(RECORDS["fay"])["issues"][0]["severity"] == "escalate"
    assert map_visit(RECORDS["ana"], ["PT"])["issues"][0]["code"] == "visit_type_not_enabled"


def test_hl7_segments_parse_to_the_same_payload_shape():
    gia = map_visit(RECORDS["gia"])
    assert gia["ok"] and gia["source"] == "hl7"
    assert gia["payload"]["patient_id"] == "P-701" and gia["payload"]["clinician_npi"] == "2345678900"
    assert gia["payload"]["start_utc"] == "2026-12-14T17:30:00Z" and gia["issues"][0]["code"] == "naive_time"
    assert map_visit("MSH|^~\\&|X\rSCH|A-9")["ok"] is False


def test_healthy_run_has_no_findings():
    r = Store().run("lakeshore", "healthy")
    assert r.customer_view == {k: {"status": "cancelled", "cancellations": 1} for k in r.platform}
    assert diagnose(r.deliveries)["verdict"] == "healthy"


def test_stale_secret_dead_letters_and_escalates():
    r = Store().run("lakeshore", "stale_secret")
    assert codes(r) == {"stale_secret", "dead_letter"}
    assert diagnose(r.deliveries)["escalate"]
    assert r.customer_view == {}


def test_slow_receiver_duplicates():
    r = Store().run("pinecrest", "slow_receiver")
    assert codes(r) == {"duplicate_side_effect"}
    assert any(m["kind"] == "duplicate_cancellation" for m in r.summary()["mismatches"])


def test_late_retry_leaves_stale_status():
    r = Store().run("lakeshore", "late_retry")
    assert codes(r) == {"out_of_order"}
    assert r.customer_view["apt_001"]["status"] == "rescheduled" and r.platform["apt_001"]["status"] == "cancelled"


def test_rejected_records_never_reach_the_platform():
    r = Store().run("harborview", "healthy")
    assert [x["record"] for x in r.rejected] == ["fay"] and len(r.accepted) == 1


def test_sql_console_is_read_only():
    r = Store().run("lakeshore", "healthy")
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
