from fastapi.testclient import TestClient

from care_desk.api import app

c = TestClient(app)


def test_run_review_and_audit():
    assert c.get("/health").status_code == 200
    out = c.post("/api/run", json={"tenant": "northwind", "member": "nw-001"}).json()
    aid = out["actions"][0]["id"]
    assert c.post(f"/api/actions/{aid}/decide", json={"tenant": "bluepeak", "approve": True}).status_code == 409
    assert c.post(f"/api/actions/{aid}/decide", json={"tenant": "northwind", "approve": True}).json()["status"] == "executed (simulated)"
    assert c.post(f"/api/actions/{aid}/decide", json={"tenant": "northwind", "approve": True}).status_code == 409
    assert c.get("/api/ops?tenant=northwind").json()["audit"][0]["event"] == "executed (simulated)"
    assert c.get("/api/ops?tenant=bluepeak").json()["audit"] == []


def test_cross_tenant_and_malformed():
    assert c.get("/api/members/nw-001?tenant=bluepeak").status_code == 404
    assert c.post("/api/run", json={"tenant": "bluepeak", "member": "nw-001"}).status_code == 404
    bad = {"resourceType": "Bundle", "entry": [{"resource": {"resourceType": "Patient", "id": "p", "birthDate": "1970-01-01", "gender": "male", "name": []}}]}
    assert c.post("/api/run", json={"tenant": "northwind", "member": "nw-001", "bundle": bad}).status_code == 422
