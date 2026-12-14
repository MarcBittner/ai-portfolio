from fastapi.testclient import TestClient

from sead import api

c = TestClient(api.app)


def test_health_and_index():
    assert c.get("/health").json()["status"] == "ok"
    assert "Application security architecture desk" in c.get("/").text


def test_portfolio_and_register():
    p = c.get("/api/portfolio").json()
    assert len(p["apps"]) == 6 and p["samples"]["bad"]
    r = c.get("/api/register/partner-api").json()
    assert r["app"]["id"] == "partner-api" and r["rows"]
    assert c.get("/api/register/nope").status_code == 404
    assert c.get("/api/register-csv/partner-api").text.startswith("id,threat")


def test_pattern_pentest_pipeline_status():
    assert c.get("/api/pattern/customer-portal").text.startswith("# Secure design pattern")
    assert c.get("/api/pentest/partner-api").json()["recommended"]
    assert c.post("/api/pipeline", json={"text": "short"}).status_code == 422
    assert c.post("/api/pipeline", json={"text": api.pipeline.SAMPLE_BAD}).json()["verdict"] == "BLOCK"
    s = c.post("/api/status", json={"decisions": {"customer-portal:TH-01": {"action": "mitigate", "note": ""}}}).json()
    assert "customer-portal:TH-01" in s["errors"]
