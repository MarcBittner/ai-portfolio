from crm_sync.api import app
from crm_sync.warehouse import CANNED
from fastapi.testclient import TestClient

c = TestClient(app)


def test_health_and_every_canned_query_runs_after_sync():
    assert c.get("/health").status_code == 200
    c.post("/api/reset")
    assert c.post("/api/sync", json={"full": True}).json()["deals_total"] > 1000
    for name, q in CANNED.items():
        r = c.post("/api/sql", json={"sql": q})
        assert r.status_code == 200 and r.json()["rows"], name


def test_write_statement_is_a_400():
    assert c.post("/api/sql", json={"sql": "DROP TABLE deals"}).status_code == 400
