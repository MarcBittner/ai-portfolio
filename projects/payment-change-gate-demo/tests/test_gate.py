from fastapi.testclient import TestClient

from paygate.api import app
from paygate.samples import SAMPLES

client = TestClient(app)
BY_ID = {s["id"]: s for s in SAMPLES}


def run(sample, **extra):
    body = {k: BY_ID[sample][k] for k in ("title", "code", "facts")} | extra
    r = client.post("/api/check", json=body)
    assert r.status_code == 200, r.text
    return r.json()


def rules(result):
    return {f["rule"] for f in result["findings"]}


def test_first_draft_is_held_for_each_fault_in_it():
    r = run("pay-risky")
    assert r["ready"] is False
    assert {"card-data", "secret", "auth", "ownership", "rate-limit", "idempotency", "unknown-outcome", "log",
            "design-note", "second-reviewer", "failure-tests", "version-matrix"} <= rules(r)


def test_corrected_change_is_ready_with_no_findings():
    r = run("pay-fixed")
    assert r["findings"] == []
    assert r["ready"] is True


def test_blocking_charge_inside_save_is_found():
    assert {"blocking-save", "idempotency", "version-matrix"} <= rules(run("auto-collect"))


def test_public_route_needs_auth_ownership_and_rate_limit():
    assert {"auth", "ownership", "rate-limit"} <= rules(run("status-link"))


def test_security_rule_cannot_be_waived():
    r = run("pay-risky", waivers={"card-data": "shipping Friday"})
    card = next(f for f in r["findings"] if f["rule"] == "card-data")
    assert card["waived"] is False and card["blocks"] is True


def test_process_rule_waived_only_with_a_reason():
    facts = BY_ID["pay-fixed"]["facts"] | {"design_note": False}
    held = run("pay-fixed", facts=facts, waivers={"design-note": "  "})
    assert held["ready"] is False
    passed = run("pay-fixed", facts=facts, waivers={"design-note": "copy fix only, lead agreed"})
    assert passed["ready"] is True
    assert "copy fix only, lead agreed" in passed["record"]


def test_open_critical_finding_blocks():
    facts = BY_ID["pay-fixed"]["facts"] | {"open_critical": 1}
    assert "open-findings" in rules(run("pay-fixed", facts=facts))


def test_oversized_code_is_refused():
    assert client.post("/api/check", json={"code": "x" * 20001}).status_code == 422
