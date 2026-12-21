from fastapi.testclient import TestClient

from pah import core
from pah.api import app

c = TestClient(app)


def run(label):
    p = next(s for s in core.SAMPLES if s["label"].startswith(label))
    return c.post("/api/signup", json={k: v for k, v in p.items() if k != "label"}).json()


def test_health():
    assert c.get("/health").json()["status"] == "ok"


def test_clean_signup_approved_and_notified():
    r = run("Clean")
    assert r["decision"] == "approved" and r["within_budget"]
    assert r["steps"][-1]["outcome"] == "queued"


def test_each_denial_stops_at_owning_service():
    assert run("Under")["stopped_on"] == "kyc"
    assert run("Outside")["stopped_on"] == "geo"
    assert run("Self")["stopped_on"] == "rg"
    assert run("Watchlist")["decision"] == "manual_review"


def test_denied_signup_sends_no_message():
    assert run("Under")["steps"][-1]["outcome"] == "skipped"


def test_missing_field_is_contract_error_not_denial():
    r = run("Missing")
    assert r["decision"] == "manual_review" and r["steps"][0]["outcome"] == "contract_error"


def test_bad_dob_rejected():
    assert c.post("/api/signup", json={"dob": "nope"}).status_code == 422


def test_breaking_change_blocked_and_slow_change_flagged():
    assert c.get("/api/changes/ssn-optional").json()["verdict"] == "blocked"
    assert c.get("/api/changes/extra-aml-rule").json()["verdict"] == "needs_review"
    assert c.get("/api/changes/sms-on-signup").json()["verdict"] == "ship"
    assert c.get("/api/changes/zzz").status_code == 404
