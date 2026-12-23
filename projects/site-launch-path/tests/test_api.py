from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient

from sitepath import db
from sitepath.api import app

client = TestClient(app)


@pytest.fixture(autouse=True)
def fresh():
    db.reset()


def get(code="PHX-01"):
    return client.get(f"/api/sites/{code}").json()


def task(site, key):
    return next(t for t in site["tasks"] if t["key"] == key)


def send(status, sequence, event_id, key="zoning", days=None, site="PHX-01"):
    body = {"event_id": event_id, "site": site, "task": key, "status": status, "sequence": sequence}
    if days is not None:
        body["expected"] = str(date.today() + timedelta(days=days))
    return client.post("/api/updates", json=body).json()


def test_delay_then_approval_moves_the_date_and_the_chain():
    before = get()
    assert before["days_late"] == 3 and before["chain"][0] == "Zoning permit"
    late = send("delayed", 1, "a", days=41)
    assert late["outcome"] == "applied" and late["site"]["days_late"] == 24
    done = send("approved", 2, "b")["site"]
    assert done["days_late"] == -5 and done["chain"][0] == "Dock equipment arrives from the factory"


def test_repeat_and_old_updates_change_nothing():
    first = send("delayed", 5, "a", days=41)["site"]
    assert send("delayed", 5, "a", days=41)["outcome"] == "duplicate"
    old = send("approved", 4, "b")
    assert old["outcome"] == "out of date" and old["site"]["forecast"] == first["forecast"]
    assert not task(old["site"], "zoning")["done"]


def test_approval_ahead_of_its_predecessor_is_held():
    r = send("approved", 1, "c", key="inspection")
    assert r["outcome"] == "exception" and not task(r["site"], "inspection")["done"]


def test_rejection_blocks_and_shows_on_the_portfolio():
    r = send("rejected", 1, "d")
    assert task(r["site"], "zoning")["blocked"] and r["site"]["holding"]["blocked"]


def test_work_cannot_skip_its_dependencies_without_a_reason():
    site = get()
    pad = task(site, "pad")
    refused = client.post(f"/api/tasks/{pad['id']}/complete")
    assert refused.status_code == 409 and "Zoning permit" in refused.json()["detail"]
    assert client.post(f"/api/tasks/{task(site, 'zoning')['id']}/complete").status_code == 409
    assert client.post(f"/api/tasks/{pad['id']}/override", json={"reason": "short"}).status_code == 422
    after = client.post(f"/api/tasks/{pad['id']}/override", json={"reason": "Pad already poured by the landlord"}).json()
    assert task(after, "pad")["overridden"] and "Override" in after["audit"][0]["action"]


def test_history_chain_detects_an_edit():
    assert send("delayed", 1, "a", days=41)["site"]["audit_intact"]
    with db.connect() as c:
        c.execute("UPDATE audit SET action = 'nothing happened' WHERE id = 2")
    assert not get()["audit_intact"]


def test_bad_input_is_rejected():
    assert client.get("/api/sites/NOPE").status_code == 404
    assert client.post("/api/tasks/99999999999/complete").status_code == 404
    body = {"event_id": "x", "site": "PHX-01", "task": "pad", "status": "approved", "sequence": 1}
    assert client.post("/api/updates", json=body).status_code == 422
    assert client.post("/api/updates", json={**body, "task": "zoning", "status": "delayed"}).status_code == 422
