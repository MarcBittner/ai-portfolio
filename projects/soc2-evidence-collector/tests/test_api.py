import time

from fastapi.testclient import TestClient

from sec import api, gateway

client = TestClient(api.app)


def _job(job):
    for _ in range(200):
        body = client.get(f"/api/job/{job}").json()
        if body["state"] == "done":
            return body
        time.sleep(0.02)
    raise AssertionError("job did not finish")


def test_collect_fix_and_evidence_pack():
    run = client.post("/api/collect", json={}).json()
    assert run["failing"] == 13
    fixed = client.post(f"/api/run/{run['id']}/approve-fix",
                        json={"check": "AWS-3", "resource": "cloudtrail", "approver": "me"}).json()
    assert fixed["failing"] == 12 and fixed["drift"]["fixed"] == ["AWS-3 cloudtrail"]
    pack = client.get(f"/api/run/{run['id']}/evidence").json()
    assert len(pack["checks"]) == 13 and pack["pack_sha256"]


def test_bad_snapshot_is_422():
    assert client.post("/api/collect", json={"snapshot": "[1]"}).status_code == 422
    assert client.post("/api/collect", json={"snapshot": "{"}).status_code == 422


def test_without_a_model_the_rules_still_answer(monkeypatch):
    monkeypatch.setattr(gateway, "URL", "")
    sample = api.intake.SAMPLES[1]
    case = client.post("/api/intake", json={"sender": sample["from"], "text": sample["text"]}).json()
    assert not case["gate"]["release"]
    done = _job(case["job"])
    assert not done["ok"] and "Model not used" in done["note"]


def test_pages():
    assert client.get("/health").json()["checks"] == 13
    assert "SOC 2 evidence collector" in client.get("/").text
    assert client.get("/api/eval").json()["ok"]
