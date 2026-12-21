from fastapi.testclient import TestClient

from socapi.api import app

c = TestClient(app)


def h(tenant, sid="t1", **extra):
    return {"x-tenant": tenant, "x-session": sid, **extra}


def test_health_and_page():
    assert c.get("/health").json() == {"ok": True}
    assert "Analyst feedback" in c.get("/").text


def test_tenant_required_and_isolated():
    assert c.get("/api/v1/alerts").status_code == 401
    assert c.get("/api/v1/alerts/AL-111", headers=h("harbor-bank")).status_code == 404
    assert c.get("/api/v1/alerts/AL-101", headers=h("harbor-bank")).status_code == 200
    assert all(a["id"] < "AL-111" for a in c.get("/api/v1/alerts?limit=100", headers=h("harbor-bank")).json()["items"])


def test_pagination():
    first = c.get("/api/v1/alerts?limit=4", headers=h("harbor-bank")).json()
    assert len(first["items"]) == 4 and first["next_cursor"] == first["items"][-1]["id"]
    rest = c.get(f"/api/v1/alerts?limit=100&cursor={first['next_cursor']}", headers=h("harbor-bank")).json()
    assert len(rest["items"]) == 6 and rest["next_cursor"] is None


def test_bulk_close_is_scoped_and_idempotent():
    body = {"dedup_key": "harbor-bank:dk-scan", "reason": "guest wifi"}
    first = c.post("/api/v1/alerts/bulk-close", json=body, headers=h("harbor-bank", "t2", **{"idempotency-key": "abcd"})).json()
    assert len(first["closed"]) == 4 and not first["replayed"]
    again = c.post("/api/v1/alerts/bulk-close", json=body, headers=h("harbor-bank", "t2", **{"idempotency-key": "abcd"})).json()
    assert again["closed"] == first["closed"] and again["replayed"]
    other = c.post("/api/v1/alerts/bulk-close", json=body, headers=h("lumen-health", "t2", **{"idempotency-key": "abcd"})).json()
    assert other["closed"] == [] and not other["replayed"]
    fresh = c.post("/api/v1/alerts/bulk-close", json=body, headers=h("harbor-bank", "t2", **{"idempotency-key": "efgh"})).json()
    assert fresh["closed"] == [] and len(fresh["skipped"]) == 4


def test_case_belongs_to_its_tenant():
    made = c.post("/api/v1/cases", json={"alert_id": "AL-101", "title": "Travel sign-ins"}, headers=h("harbor-bank", "t3"))
    assert made.status_code == 201
    assert c.get(f"/api/v1/cases/{made.json()['id']}", headers=h("lumen-health", "t3")).status_code == 404
    assert c.post("/api/v1/cases", json={"alert_id": "AL-111", "title": "nope nope"}, headers=h("harbor-bank", "t3")).status_code == 404


def test_demo_endpoints_work_without_a_model():
    r = c.post("/api/feedback/read").json()
    assert r["tier"] == "none" and r["ranking"][0]["theme"] == "duplicate-noise"
    b = c.post("/api/feedback/brief", json={"theme": "duplicate-noise"}).json()
    assert b["why_by"] == "code" and "3 customers" in b["why"]
    assert c.post("/api/contract/check", json={"id": "c2"}).json()["breaking"]
    assert c.post("/api/review", json={"id": "d2"}).json()["gate"] == "BLOCKED"
    assert c.post("/api/review", json={"id": "zz"}).status_code == 404
