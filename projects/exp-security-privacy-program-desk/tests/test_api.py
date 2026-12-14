from fastapi.testclient import TestClient

from spd import api

c = TestClient(api.app)


def test_health_and_index():
    assert c.get("/health").json()["status"] == "ok"
    assert "Security and privacy program desk" in c.get("/").text


def test_portfolio_and_register():
    p = c.get("/api/portfolio").json()
    assert len(p["apps"]) == 6 and set(p["vendors"]) >= {"call-transcriber", "agent-assistant"} and p["redact_sample"]
    r = c.get("/api/register/agent-assistant").json()
    assert r["app"]["id"] == "agent-assistant" and r["rows"]
    assert c.get("/api/register/nope").status_code == 404
    assert c.get("/api/register-csv/agent-assistant").text.startswith("id,risk")


def test_pia_vendor_redact_status():
    assert c.get("/api/pia/call-transcriber").text.startswith("# Privacy impact assessment")
    assert c.post("/api/vendor-review", json={"doc": "short", "data": "regulated"}).status_code == 422
    assert c.post("/api/vendor-review", json={"doc": "x" * 30, "data": "bogus"}).status_code == 422
    v = api.vendor.VENDORS["agent-assistant"]
    assert c.post("/api/vendor-review", json={"doc": v["doc"], "data": "regulated"}).json()["decision"] == "reject"
    r = c.post("/api/redact", json={"text": api.redact.SAMPLE}).json()
    assert r["found"] == 6 and "123-45-6789" not in r["text"] and "[SSN]" in r["text"]
    s = c.post("/api/status", json={"decisions": {"agent-assistant:PR-07": {"action": "mitigate", "note": ""}}}).json()
    assert "agent-assistant:PR-07" in s["errors"]
