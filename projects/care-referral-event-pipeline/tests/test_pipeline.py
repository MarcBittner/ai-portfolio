from fastapi.testclient import TestClient

from care_referral_pipeline.api import app, pipe
from care_referral_pipeline.pipeline import luhn_ok, redact

client = TestClient(app)
BODY = {"patient_label": "Mrs. R", "age": 78, "income_pct_fpl": 140, "conditions": 3,
        "mobility_limited": True,
        "notes": "SSN 078-05-1120 member 4539578763621486 call 415-555-0142 born 1947-03-02"}


def post(key, **over):
    return client.post("/api/referrals", json={**BODY, **over}, headers={"Idempotency-Key": key})


def test_luhn_and_redaction_masks_valid_only():
    assert luhn_ok("4539578763621486")
    text, f = redact("ssn 078-05-1120 bad 000-12-3456 card 4539578763621487")
    assert "[SSN]" in text and "000-12-3456" in text and "4539578763621487" in text
    assert [x["kind"] for x in f] == ["SSN"]
    assert all("value" not in x for x in f)


def test_end_to_end_routes_and_never_logs_raw_pii():
    r = post("k-e2e-1").json()
    assert r["referral"]["status"] == "routed"
    programs = {t["program"] for t in r["referral"]["tasks"]}
    assert programs == {"home-delivered-meals", "non-emergency-transport", "in-home-care",
                        "care-management"}
    log = str(client.get("/api/events").json())
    for raw in ("078-05-1120", "4539578763621486", "415-555-0142", "1947-03-02"):
        assert raw not in log


def test_duplicate_key_is_not_reprocessed():
    a = post("k-dup-1").json()
    n = client.get("/api/metrics").json()["events"]
    b = post("k-dup-1").json()
    assert b["duplicate"] and b["id"] == a["id"]
    assert client.get("/api/metrics").json()["events"] == n


def test_fault_retries_once_then_succeeds():
    r = post("k-fault-1", simulate_fault=True).json()
    assert r["referral"]["status"] == "routed"
    types = [e["type"] for e in client.get("/api/events").json() if e["referral_id"] == r["id"]]
    assert "StageRetried" in types and "DeadLettered" not in types


def test_dead_letter_after_three_failures():
    rid, _ = pipe.submit("k-dl-1", {**BODY, "simulate_fault": False})
    pipe.failures_left[rid] = 5
    pipe.drain()
    assert pipe.referrals[rid]["status"] == "dead-lettered"
    assert client.get("/api/dead-letters").json()[-1]["referral_id"] == rid


def test_no_match_goes_to_human_review():
    r = post("k-none-1", age=30, income_pct_fpl=400, conditions=0, mobility_limited=False).json()
    assert r["referral"]["status"] == "needs-review"


def test_replay_matches_live_state_and_validation_rejects():
    assert client.get("/api/replay").json()["matches"] is True
    assert post("k-bad-1", age=500).status_code == 422
    assert client.get("/api/referrals/R-9999").status_code == 404
    assert client.get("/health").json() == {"status": "ok"}
    assert "Care referral" in client.get("/").text
