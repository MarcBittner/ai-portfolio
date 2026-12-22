from datetime import date

import pytest
from fastapi.testclient import TestClient

from form_platform_vuln_fix_desk import core, probes
from form_platform_vuln_fix_desk.api import app

client = TestClient(app)
IDS = [f["id"] for f in core.FINDINGS]
TODAY = date(2030, 1, 1)


@pytest.mark.parametrize("fid", IDS)
def test_current_code_is_exploitable_and_the_fix_closes_it(fid):
    module = core.BY_ID[fid]["module"]
    assert any(c["kind"] == "attack" and not c["ok"] for c in probes.run(module, "before"))
    assert all(c["ok"] for c in probes.run(module, "after"))


@pytest.mark.parametrize("fid", IDS)
def test_gate_lets_only_the_real_fix_through(fid):
    assert core.evaluate(fid, "after", {})["mergeable"]
    for version in ("before", "quick"):
        result = core.evaluate(fid, version, {})
        assert not result["gate"][0]["ok"], (fid, version)


def test_turning_the_scanner_off_does_not_open_the_gate():
    result = core.evaluate("VULN-103", "quick", {"enabled": []})
    assert result["gate"][2]["ok"] and not result["mergeable"]


def test_suppression_needs_reason_and_live_expiry():
    good = {"rule": "SEC001", "file": "esign", "reason": "header name, not a secret", "expires": "2030-02-01"}
    for change, hidden in (({}, True), ({"expires": "2029-12-31"}, False), ({"expires": "2031-01-01"}, False), ({"reason": "no"}, False)):
        out = core.tooling({"suppressions": [{**good, **change}]}, today=TODAY)
        assert [f["suppressed"] for f in out["findings"] if f["rule"] == "SEC001"] == [hidden]
        assert bool(out["problems"]) is not hidden


def test_score_shows_what_a_disabled_rule_misses():
    assert core.tooling({})["score"] == {"caught": 6, "false_alarms": 1, "missed": 0}
    assert core.tooling({"enabled": ["SQL001"]})["score"] == {"caught": 2, "false_alarms": 0, "missed": 4}


def test_review_refuses_a_failing_change_and_approves_the_fix():
    body = {"finding": "VULN-102", "candidate": "quick", "decision": "approve", "reviewer": "R. Lee"}
    assert client.post("/api/review", json=body).json()["status"] == "refused"
    assert client.post("/api/review", json={**body, "candidate": "after"}).json()["status"] == "approved, ready to merge"


def test_pages_and_change_request():
    assert client.get("/health").json() == {"status": "ok"}
    assert "Triage queue" in client.get("/").text
    assert client.get("/api/queue").json()["findings"][0]["id"] == "VULN-104"
    text = client.post("/api/evaluate", json={"finding": "VULN-101", "candidate": "after"}).json()["change_request"]
    assert "+" in text and "AND tenant_id = ?" in text and "- [x] Every attack is blocked" in text
    assert client.post("/api/evaluate", json={"finding": "nope"}).status_code == 404
