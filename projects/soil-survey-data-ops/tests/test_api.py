from fastapi.testclient import TestClient

from soilops.api import app
from soilops.review import scan, verdict

client = TestClient(app)

GOOD = {"x": 0.4, "y": 0.6, "depth_cm": 30, "organic_carbon_pct": 2.5, "ph": 6.5, "bulk_density": 1.3}


def test_fields_and_summary_use_sql_aggregates():
    fields = client.get("/api/fields").json()
    assert fields[0]["name"] == "North 40"
    s = client.get("/api/fields/1/summary").json()
    assert s["samples"] >= 14 and s["carbon_min"] <= s["carbon_mean"] <= s["carbon_max"]
    assert s["carbon_stock_t_per_acre"] > 10


def test_add_sample_round_trip_changes_summary():
    before = client.get("/api/fields/2/summary").json()["samples"]
    r = client.post("/api/fields/2/samples", json=GOOD)
    assert r.status_code == 201 and r.json()["source"] == "api"
    assert client.get("/api/fields/2/summary").json()["samples"] == before + 1


def test_validation_rejects_out_of_range_and_bad_depth():
    assert client.post("/api/fields/1/samples", json={**GOOD, "ph": 14}).status_code == 422
    assert client.post("/api/fields/1/samples", json={**GOOD, "depth_cm": 45}).status_code == 422
    assert client.post("/api/fields/99/samples", json=GOOD).status_code == 404


def test_metrics_count_requests_by_route_and_status():
    client.get("/api/fields/99/summary")
    text = client.get("/metrics").text
    assert 'route="/api/fields/{field_id}/summary",status="404"' in text
    assert "http_request_duration_seconds_count" in text
    assert client.get("/health", headers={"x-request-id": "abc123"}).headers["x-request-id"] == "abc123"


def test_ops_snapshot_lists_pipeline_and_recent_requests():
    client.get("/health")
    o = client.get("/api/ops").json()
    assert o["requests"] > 0 and o["recent"][0]["route"] == "/health"


def test_review_blocks_sql_built_from_a_string():
    diff = '+    conn.execute(f"SELECT * FROM samples WHERE field_id = {field_id}")\n+    return rows\n'
    r = client.post("/api/review", json={"diff": diff}).json()
    assert r["verdict"] == "block" and r["findings"][0]["rule"] == "sql-injection"
    assert r["explanation"]["tier"] == "offline"


def test_review_ignores_removed_lines_and_approves_clean_diff():
    diff = '-    api_key = "abcdef123456"\n+    api_key = os.environ["API_KEY"]\n'
    assert verdict(scan(diff)) == "approve"
    assert client.post("/api/review", json={"diff": diff}).json()["findings"] == []


def test_review_flags_secret_tls_and_skipped_test():
    diff = '+TOKEN = "sk_live_abcdef"\n+requests.get(u, verify=False)\n+@pytest.mark.skip\n'
    rules = {f.rule for f in scan(diff)}
    assert rules == {"hardcoded-secret", "tls-verification-off", "disabled-test"}
