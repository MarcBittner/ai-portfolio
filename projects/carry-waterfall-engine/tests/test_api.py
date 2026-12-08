import sqlite3

import pytest
from fastapi.testclient import TestClient

from carry_engine import api, data

c = TestClient(api.app)


def test_guided_path(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    h = {"x-workspace": "t1"}
    assert c.get("/health").status_code == 200
    assert c.post("/api/run", headers=h).status_code == 409
    p = c.post("/api/read", headers=h, json={"text": data.MEMOS["clean"]["text"]}).json()
    body = {"proposal_id": p["id"], "user": "analyst"}
    assert c.post("/api/approve", headers=h, json=body).status_code == 403
    assert c.post("/api/approve", headers=h, json={**body, "user": "controller"}).status_code == 200
    run = c.post("/api/run", headers=h).json()
    assert run["gp_total"] > 0
    assert c.post("/api/explain", headers=h, json={"member": "Partner"}).status_code == 200
    assert c.get("/api/audit", headers=h).json()["chain"]["ok"]
    assert not c.post("/api/tamper", headers=h).json()["copy"]["ok"]
    bad = c.post("/api/read", headers=h, json={"text": data.MEMOS["conflict"]["text"]}).json()
    r = c.post("/api/approve", headers=h, json={"proposal_id": bad["id"], "user": "controller"})
    assert r.status_code == 409
    with pytest.raises(sqlite3.IntegrityError):
        api.SPACES["t1"].log.db.execute("DELETE FROM audit")
