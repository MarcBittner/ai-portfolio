from fastapi.testclient import TestClient

from billing_desk.api import app

c = TestClient(app)
TICKET = {"session": "s1", "account": "AC-101", "text": "We were charged twice for November."}


def test_nothing_issued_without_the_right_approver():
    assert c.get("/health").status_code == 200
    p = c.post("/api/triage", json=TICKET).json()
    assert p["status"] == "needs_approval" and c.get("/api/log?session=s1").json()["log"] == []
    url = f"/api/proposals/{p['id']}/decide"
    assert c.post(url, json={"session": "other", "approve": True, "role": "billing lead"}).status_code == 409
    assert c.post(url, json={"session": "s1", "approve": True, "role": "support agent"}).status_code == 403
    done = c.post(url, json={"session": "s1", "approve": True, "role": "billing lead"}).json()
    assert done["status"] == "credit issued (simulated)" and done["after_min"] < done["before_min"]
    assert c.post(url, json={"session": "s1", "approve": True, "role": "billing lead"}).status_code == 409
    assert c.post("/api/triage", json=TICKET).json()["amount"] == 0


def test_bad_input():
    assert c.post("/api/triage", json={**TICKET, "account": "nope"}).status_code == 404
    assert c.get("/api/cases/nope?tickets=1&minutes=1").status_code == 422
    assert c.post("/mcp", json={"id": 1, "method": "tools/call", "params": {"name": "check_credit"}}).json()["error"]
