from fastapi.testclient import TestClient

from gpu_qualify.api import app

client = TestClient(app)


def setup_function():
    client.post("/api/reset")


def test_health_and_index():
    assert client.get("/health").json()["ok"] is True
    assert "gpu-node-qualifier" in client.get("/").text


def test_analyze_then_flow():
    a = client.post("/api/analyze", json={}).json()
    assert len(a["findings"]) == 5 and a["findings"][0]["note"]["source"].startswith("offline")
    fid = "n03-fallen_off_bus-5"
    c = client.post("/api/propose", json={"finding": fid}).json()
    assert c["status"] == "pending"
    r = client.post("/api/apply", json={"change": c["id"]})
    assert r.status_code == 403
    assert (
        client.post("/api/decide", json={"change": c["id"], "approve": True}).json()["status"]
        == "approved"
    )
    assert (
        client.post("/api/apply", json={"change": c["id"]}).json()["status"]
        == "applied (simulated)"
    )
    assert [n["state"] for n in client.get("/api/fleet").json()["nodes"]].count("drained") == 1
    assert len(client.get("/api/changes").json()["audit"]) >= 3


def test_rack_drain_blocked():
    c = client.post("/api/propose", json={"rack": "r1"}).json()
    assert c["status"] == "blocked"
    assert client.post("/api/decide", json={"change": c["id"], "approve": True}).status_code == 409


def test_unknown_inputs():
    assert client.post("/api/propose", json={"finding": "zz"}).status_code == 404
    assert client.post("/api/propose", json={}).status_code == 422
    assert client.post("/api/apply", json={"change": "CHG-999"}).status_code == 404


def test_xid_and_eval():
    d = client.post("/api/xid", json={"log": "NVRM: Xid (PCI:0000:41:00): 48, DBE"}).json()
    assert d["cause"] == "hardware"
    assert client.get("/api/eval").json()["gate_pass"] is True


def test_llm_flag_without_gateway_stays_offline(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    a = client.post("/api/analyze", json={"use_llm": True}).json()
    assert a["findings"][0]["note"]["source"].startswith("offline")
