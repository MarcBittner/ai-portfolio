from fastapi.testclient import TestClient

from changedesk.api import SAMPLES, app

client = TestClient(app)


def submit(sample_id):
    s = next(x for x in SAMPLES if x["id"] == sample_id)
    return client.post("/api/changes", json={"tenant": s["tenant"], "text": s["text"]}).json()


def test_guided_path():
    assert client.get("/").status_code == 200
    assert client.get("/health").json()["status"] == "ok"
    routine = submit("routine")
    assert routine["verdict"] == "needs-approval"
    done = client.post(f"/api/changes/{routine['id']}/approval", json={"approver": "on-call operator"}).json()
    assert done["status"] == "applied" and done["audit_verified"]
    assert submit("boundary")["verdict"] == "blocked"
    assert submit("hostile")["verdict"] == "blocked"
    bad = submit("badrollout")
    rolled = client.post(f"/api/changes/{bad['id']}/approval",
                         json={"approver": "on-call operator", "inject_fault": True}).json()
    assert rolled["status"] == "rolled back"


def test_approval_cannot_be_skipped():
    blocked = submit("hostile")
    url = f"/api/changes/{blocked['id']}/approval"
    assert client.post(url, json={"approver": "on-call operator"}).status_code == 409
    waiting = submit("routine")
    url = f"/api/changes/{waiting['id']}/approval"
    assert client.post(url, json={"approver": "security reviewer"}).status_code == 403
