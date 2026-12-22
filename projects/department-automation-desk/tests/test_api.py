from fastapi.testclient import TestClient

from opsdesk.api import app

client = TestClient(app)


def test_rollout_needs_every_item_reviewed():
    client.post("/api/reset")
    state = client.post("/api/pilots/invoices/run", json={}).json()
    assert client.post("/api/pilots/invoices/rollout").status_code == 409
    for item in state["pilots"]["invoices"]["items"]:
        client.post(f"/api/pilots/invoices/items/{item['id']}", json={"verdict": "approve"})
    done = client.post("/api/pilots/invoices/rollout").json()
    assert done["hours_saved"] > 0


def test_new_request_is_scored_and_gets_a_brief():
    client.post("/api/reset")
    got = client.post("/api/requests", json={"team": "People", "title": "Set up new starters",
                                             "pain": "Details are copied into four tools.", "runs": 12,
                                             "minutes": 45, "systems": 4, "sensitive": True}).json()
    row = next(r for r in got["requests"] if r["key"] == got["key"])
    assert row["brief"]["source"] == "template" and row["verdict"] in {"Build now", "Queue"}
