from fastapi.testclient import TestClient

from appsec_orch.api import app

c = TestClient(app)


def test_health_and_index():
    assert c.get("/health").json()["ok"] is True
    assert "Try this" in c.get("/").text


def test_scan_roundtrip():
    d = c.post("/api/scan").json()
    assert d["raw_count"] == 18 and len(d["findings"]) == 17 and d["orchestrated"]["open"] == 12
    assert len(d["chains"]) == 2 and len(d["policies"]) == 3


def test_explain_falls_back_without_gateway():
    fid = c.post("/api/scan").json()["findings"][0]["id"]
    r = c.post("/api/explain", json={"id": fid}).json()
    assert r["tier"] == "offline" and "Fix:" in r["text"]
    assert c.post("/api/explain", json={"id": "nope"}).status_code == 404


def test_target_and_eval():
    assert c.get("/api/target").json()["repo"] == "ledger-svc"
    assert c.get("/api/evaluate").json()["pass"] is True
