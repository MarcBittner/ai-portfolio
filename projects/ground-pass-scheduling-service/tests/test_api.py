from fastapi.testclient import TestClient

from passsvc import api, gateway

client = TestClient(api.app)
A = {"x-api-key": "demo-key-aurora", "x-visitor-id": "t1"}
B = {"x-api-key": "demo-key-basalt", "x-visitor-id": "t1"}
SAMPLE = {"text": "AUR-2 needs 12 GB of imagery by 07:00 on X-band"}


def test_key_required():
    assert client.get("/api/passes").status_code == 401
    assert client.get("/api/passes", headers={"x-api-key": "nope"}).status_code == 401


def test_plan_approve_downlink_and_tenant_isolation():
    plan = client.post("/api/requests", json=SAMPLE, headers=A).json()
    pid = plan["plan_id"]
    assert client.post(f"/api/plans/{pid}/downlink", headers=A).status_code == 409
    assert client.post(f"/api/plans/{pid}/approve", headers=B).status_code == 404
    assert client.post(f"/api/plans/{pid}/approve", headers=A).status_code == 200
    assert client.post(f"/api/plans/{pid}/approve", headers=A).status_code == 409
    assert client.post(f"/api/plans/{pid}/downlink", headers=A).json()["checksum_ok"]
    assert client.get("/api/bookings", headers=B).json() == []
    assert all(pid not in a["detail"] for a in client.get("/api/audit", headers=B).json())
    other = client.post("/api/requests", json={"text": "BAS-1 9 GB by 12:00"}, headers=B).json()
    assert any("already booked" in s["reason"] for s in other["skipped"])


def test_other_tenants_satellite_is_rejected():
    r = client.post("/api/requests", json={"text": "BAS-1 5 GB by 08:00"}, headers=A)
    assert r.status_code == 422


def test_stale_plan_cannot_double_book():
    a = {**A, "x-visitor-id": "t2"}
    first = client.post("/api/requests", json=SAMPLE, headers=a).json()["plan_id"]
    second = client.post("/api/requests", json=SAMPLE, headers=a).json()["plan_id"]
    assert client.post(f"/api/plans/{first}/approve", headers=a).status_code == 200
    assert client.post(f"/api/plans/{second}/approve", headers=a).status_code == 409


def test_model_failure_falls_back_to_rules(monkeypatch):
    def boom(*_a, **_k):
        raise RuntimeError("gateway unreachable (test)")

    monkeypatch.setattr(gateway, "chat", boom)
    r = client.post("/api/requests", json={**SAMPLE, "use_model": True}, headers=A).json()
    assert r["reader"]["source"] == "rules" and "unreachable" in r["reader"]["note"]
