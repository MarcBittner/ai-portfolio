from fastapi.testclient import TestClient

from pack_wallet.api import app

client = TestClient(app)
H = {"x-session": "test-session-1"}


def test_health_and_page():
    assert client.get("/health").json()["ok"]
    assert "Card pack wallet" in client.get("/").text


def test_buy_flow_and_refusal():
    state = client.get("/api/state", headers=H).json()
    assert state["balanced"] and len(state["breaks"]) == 5
    r = client.post("/api/do/buy", headers=H, json={"key": "key_000001", "pack": "elite"})
    assert r.status_code == 200 and r.json()["state"]["balanced"]
    r = client.post("/api/do/withdraw", headers=H, json={"key": "key_000002", "cents": 99999})
    assert r.status_code == 409


def test_bad_session_rejected():
    assert client.get("/api/state", headers={"x-session": "../../etc"}).status_code == 400


def test_recon_without_model_uses_rules(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    brk = client.get("/api/state", headers=H).json()["breaks"][0]["id"]
    p = client.post("/api/recon/propose", headers=H, json={"break_id": brk}).json()
    assert p["source"].startswith("offline rules")
    assert client.post("/api/recon/approve", headers=H, json={"break_id": brk}).status_code == 200
