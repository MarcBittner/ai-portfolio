import pytest
from fastapi.testclient import TestClient

from casedesk.api import app
from casedesk.data import SAMPLES


@pytest.fixture
def c(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    cl = TestClient(app, headers={"x-session": "t1"})
    cl.post("/api/reset")
    return cl


def token(c, cid="portal-intake", sec="demo-portal-secret"):
    r = c.post("/services/oauth2/token", data={"grant_type": "client_credentials", "client_id": cid, "client_secret": sec})
    return {"authorization": "Bearer " + r.json()["access_token"]} if r.status_code == 200 else r


def test_health_and_page(c):
    assert c.get("/health").json()["ok"]
    assert "service-case-triage-desk" in c.get("/").text


def test_bad_secret_and_grant(c):
    assert token(c, sec="x").status_code == 400
    assert c.post("/services/oauth2/token", data={"grant_type": "password"}).status_code == 400


def test_api_requires_token_and_scope(c):
    u = "/services/data/v60.0/sobjects/Case"
    assert c.post(u, json=SAMPLES["billing"]).status_code == 401
    assert c.post(u, json=SAMPLES["billing"], headers=token(c, "reporting-bi", "demo-reporting-secret")).status_code == 403
    assert c.get("/services/data/v60.0/query").status_code == 401


def test_create_review_route_and_read_back(c):
    h = token(c)
    r = c.post("/services/data/v60.0/sobjects/Case", json=SAMPLES["billing"], headers=h)
    assert r.status_code == 201
    cid = r.json()["id"]
    case = r.json()["case"]
    assert case["queue"] == "Triage" and case["suggestion"]["redactions"]["EMAIL"] == 1
    v = c.post(f"/api/cases/{cid}/review", json={"action": "accept"}).json()
    assert v["queue"] == "Billing Desk"
    got = c.get(f"/services/data/v60.0/sobjects/Case/{cid}", headers=h).json()
    assert got["status"] == "Open"
    assert c.get("/services/data/v60.0/query", headers=token(c, "reporting-bi", "demo-reporting-secret")).json()["totalSize"] == 1
    assert c.get("/api/state").json()["queues"]["Billing Desk"][0]["id"] == cid


def test_validation_error_shape(c):
    r = c.post("/services/data/v60.0/sobjects/Case", json=SAMPLES["urgent"], headers=token(c))
    assert r.status_code == 400 and r.json()[0]["message"].startswith("VR5")


def test_simulated_model_failure_is_visible(c):
    r = c.post("/services/data/v60.0/sobjects/Case?simulate=timeout", json=SAMPLES["billing"], headers=token(c))
    assert "must review" in r.json()["case"]["suggestion"]["error"]


def test_unknown_case_and_bad_review(c):
    assert c.post("/api/cases/nope/review", json={"action": "accept"}).status_code == 404
    assert c.get("/services/data/v60.0/sobjects/Case/nope", headers=token(c)).status_code == 404
