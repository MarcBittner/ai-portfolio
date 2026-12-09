import time

from fastapi.testclient import TestClient

from itma import api, gateway

c = TestClient(api.app)


def make():
    s = c.get("/api/samples").json()[0]
    return c.post("/api/models", json={"feature": s["title"], "text": s["text"]}).json()


def test_health_index_library_eval():
    assert c.get("/health").json()["status"] == "ok"
    assert "Identity threat-model assistant" in c.get("/").text
    assert len(c.get("/api/library").json()) == 12
    assert c.get("/api/eval").json()["pass"]


def test_track_a_mitigation_and_make_tickets():
    m = make()
    tid = m["items"][0]["id"]
    before = len(c.get(f"/api/models/{m['id']}/tickets").json())
    assert c.post(f"/api/models/{m['id']}/threats/{tid}", json={"status": "verified"}).status_code == 422
    r = c.post(f"/api/models/{m['id']}/threats/{tid}", json={"status": "verified", "note": "test run 88 passed"})
    assert r.status_code == 200
    assert len(c.get(f"/api/models/{m['id']}/tickets").json()) == before - 1


def test_unknown_ids_and_short_text():
    assert c.get("/api/models/nope/tickets").status_code == 404
    assert c.post(f"/api/models/{make()['id']}/threats/T99", json={"status": "open"}).status_code == 404
    assert c.post("/api/models", json={"text": "short"}).status_code == 422


def test_draft_without_gateway_says_so(monkeypatch):
    monkeypatch.setattr(gateway, "URL", "")
    job = c.post(f"/api/models/{make()['id']}/draft").json()["job"]
    for _ in range(50):
        j = c.get("/api/jobs/" + job).json()
        if j["state"] == "done":
            break
        time.sleep(0.05)
    assert j["used"] is False and "Model not used" in j["note"]
