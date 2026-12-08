import pytest
from fastapi.testclient import TestClient

from deliverydesk.api import app

c = TestClient(app)


@pytest.fixture(autouse=True)
def reset():
    c.post("/api/modes/reset")
    c.post("/api/exceptions/reset")


def test_health_and_estate():
    assert c.get("/health").json()["ok"]
    e = c.get("/api/estate").json()
    assert len(e["repos"]) == 5 and e["summary"]["integration_failures"]
    assert any("behaviour tests" in a["kind"] for a in e["ai_assets"])


def test_findings_have_decisions():
    fs = c.get("/api/findings").json()
    assert all(f["decision"]["reasons"] for f in fs)


def test_promote_applies_only_when_verdict_ok():
    r = c.post("/api/promote", json={"check": "sast", "to": "block", "apply": True}).json()
    assert r["verdict"] == "stay and tune" and not r["applied"]
    assert c.get("/api/estate").json()["modes"]["sast"] == "report-only"
    r = c.post("/api/promote", json={"check": "iac", "to": "block", "apply": True}).json()
    assert r["applied"] and c.get("/api/estate").json()["modes"]["iac"] == "block"
    assert c.post("/api/promote", json={"check": "nope", "to": "block"}).status_code == 400


def test_suppress_repeated_changes_verdict():
    r = c.post("/api/promote", json={"check": "sast", "to": "block", "suppress_repeated": True}).json()
    assert r["verdict"] == "promote" and r["suppressed"] == ["hardcoded-test-token"]


def test_push_blocked_and_clean():
    d = c.get("/api/push/sample").json()["diff"]
    r = c.post("/api/push", json={"diff": d}).json()
    assert r["verdict"]["push"] == "blocked" and len(r["findings"]) == 2 and "AKIAJ7QP" not in str(r)
    assert c.post("/api/push", json={"diff": "+++ b/a.py\n@@ -1 +1,2 @@\n+x = 1\n"}).json()["verdict"]["push"] == "allowed"


def test_exception_flow():
    r = c.post("/api/exceptions", json={"finding": "F-108", "owner": "lee@example.test", "reason": "Image is replaced next sprint and has no network path", "expiry": "2027-01-05"}).json()
    assert r["status"] == "approved"
    d = c.get("/api/exceptions").json()
    assert d["audit"][-1]["exception"] == r["id"] and d["repeated"]
    pr = c.post("/api/exceptions/pr", json={"rule": "hardcoded-test-token"}).json()
    assert "suppressions" in pr["pr"]["diff"] and pr["description"]["source"].startswith("offline")
    assert c.post("/api/exceptions/pr", json={"rule": "nothing"}).status_code == 404


def test_fix_and_metrics_and_eval():
    f = c.post("/api/fix", json={"repo": "api", "advisory": "ADV-2026-0412"}).json()
    assert f["proposal"]["to"] == "2.3.5" and "2.3.5" in f["description"]["text"]
    assert c.post("/api/fix", json={"repo": "x", "advisory": "ADV-2026-0412"}).status_code == 404
    assert c.get("/api/metrics").json()["counts"]["fixed"] == 4
    assert c.get("/api/eval").json()["gate_pass"]
    assert len(c.get("/api/advisories").json()) == 3
