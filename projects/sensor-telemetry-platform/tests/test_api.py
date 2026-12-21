from fastapi.testclient import TestClient

from sensor_platform.api import app

client = TestClient(app)


def test_health_and_index():
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["ok"] is True
    page = client.get("/")
    assert page.status_code == 200
    assert "Sensor telemetry platform" in page.text


def test_simulate_query_and_roles():
    s = "s-query"
    sim = client.post("/api/simulate", json={"session": s, "seed": 7})
    assert sim.status_code == 200
    receipt = sim.json()["receipt"]
    assert receipt["quarantined_events"] == 5
    assert receipt["duplicate_events"] == 12
    fleet = client.get(f"/api/fleet?session={s}").json()
    assert fleet["fleet"]["count"] == 24
    assert len(fleet["slo"]["slis"]) == 4

    ok = client.post("/api/timeseries", json={
        "session": s, "device_id": "STN-001", "metric": "co2_ppm", "bucket": "1h", "role": "analyst"})
    assert ok.status_code == 200
    assert ok.json()["summary"]["points"] >= 240
    assert ok.json()["summary"]["buckets"] == 240
    assert ok.json()["device_id"] == "STN-001"

    denied = client.post("/api/timeseries", json={
        "session": s, "device_id": "STN-001", "metric": "co2_ppm", "bucket": "raw", "role": "partner"})
    assert denied.status_code == 403

    partner = client.post("/api/timeseries", json={
        "session": s, "device_id": "STN-001", "metric": "co2_ppm", "bucket": "1d", "role": "partner"})
    assert partner.status_code == 200
    assert partner.json()["device_id"].startswith("PT-")
    assert partner.json()["device_id"] != "STN-001"

    exported = client.post("/api/export", json={
        "session": s, "device_id": "STN-001", "metric": "co2_ppm", "bucket": "1h", "role": "analyst"})
    assert exported.status_code == 200
    assert exported.json()["rows"] == 240
    assert exported.json()["csv"].startswith("ts,count,min,max,avg")
    denied_export = client.post("/api/export", json={
        "session": s, "device_id": "STN-001", "metric": "co2_ppm", "bucket": "1d", "role": "partner"})
    assert denied_export.status_code == 403


def test_retention_requires_admin_and_is_audited():
    s = "s-ret"
    client.post("/api/simulate", json={"session": s, "seed": 7})
    preview = client.post("/api/retention/preview", json={
        "session": s, "raw_days": 3, "hourly_days": 5, "daily_days": 30})
    assert preview.status_code == 200
    assert preview.json()["expiring"]["raw"] > 0
    refused = client.post("/api/retention/apply", json={
        "session": s, "raw_days": 3, "hourly_days": 5, "daily_days": 30, "role": "analyst"})
    assert refused.status_code == 403
    applied = client.post("/api/retention/apply", json={
        "session": s, "raw_days": 3, "hourly_days": 5, "daily_days": 30, "role": "admin"})
    assert applied.status_code == 200
    assert applied.json()["dropped"]["raw"] > 0
    bad = client.post("/api/retention/apply", json={
        "session": s, "raw_days": 10, "hourly_days": 5, "daily_days": 30, "role": "admin"})
    assert bad.status_code == 400
    log = client.get(f"/api/audit?session={s}").json()
    assert log["verify"]["ok"] is True
    actions = [e["action"] for e in log["entries"]]
    assert "refused" in actions and "retention applied" in actions


def test_platform_blocked_change_then_alternative_applies():
    s = "s-plat"
    analysis = client.post("/api/platform/analyze", json={"session": s})
    assert analysis.status_code == 200
    findings = analysis.json()["findings"]
    api_finding = next(f for f in findings if f["kind"] == "api_no_auth")
    assert api_finding["blast"]["blocked"] is True

    blocked = client.post("/api/platform/approve", json={"session": s, "change": api_finding["id"]})
    assert blocked.status_code == 422
    alt_id = api_finding["alternative"]["id"]
    assert client.post("/api/platform/approve", json={"session": s, "change": alt_id}).status_code == 200
    applied = client.post("/api/platform/apply", json={"session": s, "change": alt_id})
    assert applied.status_code == 200
    assert applied.json()["after"]["controls_ok"] == applied.json()["before"]["controls_ok"] + 1
    before = client.get(f"/api/platform?session={s}").json()
    assert "aws_apigatewayv2_authorizer" in before["terraform"]

    again = client.post("/api/platform/analyze", json={"session": s}).json()["findings"]
    enforce = next(f for f in again if f["kind"] == "api_no_auth")
    assert enforce["blast"]["blocked"] is False
    assert client.post("/api/platform/apply", json={"session": s, "change": enforce["id"]}).status_code == 409
    assert client.post("/api/platform/approve", json={"session": s, "change": enforce["id"]}).status_code == 200
    assert client.post("/api/platform/apply", json={"session": s, "change": enforce["id"]}).status_code == 200
    after = client.post("/api/platform/analyze", json={"session": s}).json()["findings"]
    assert not [f for f in after if f["kind"] == "api_no_auth"]


def test_pipeline_review_endpoint():
    s = "s-pipe"
    samples = client.get("/api/pipeline/samples").json()["samples"]
    unsafe = client.post("/api/pipeline/review", json={
        "session": s, "sample": "consumer-release-unsafe", "use_llm": False}).json()
    assert unsafe["verdict"] == "block"
    assert "unpinned_image" in unsafe["rules"]
    safe = client.post("/api/pipeline/review", json={
        "session": s, "sample": "consumer-release-safe", "use_llm": False}).json()
    assert safe["verdict"] == "pass"
    assert "consumer-release-safe" in samples
    bad = client.post("/api/pipeline/review", json={"session": s, "plan": "  "})
    assert bad.status_code == 400
    log = client.get(f"/api/audit?session={s}").json()
    assert log["verify"]["ok"] is True
    assert sum(1 for e in log["entries"] if e["action"] == "release reviewed") == 2
