import time

from fastapi.testclient import TestClient

from atoep import api, gateway

c = TestClient(api.app)


def test_health_and_index():
    assert c.get("/health").status_code == 200
    assert "ATO evidence pipeline" in c.get("/").text


def test_run_poam_csv_and_ssp():
    r = c.post("/api/run", json={"snapshot": "current"}).json()
    assert r["gate"]["exit_code"] == 1 and "exit code 1" in r["log"]
    csv = c.get(f"/api/run/{r['id']}/poam.csv").text
    assert csv.splitlines()[0].startswith("POAM ID") and "POAM-001" in csv
    s = c.get(f"/api/run/{r['id']}/ssp").json()
    assert "## SC-28" in s["markdown"] and any(x["control"] == "AC-6" for x in s["controls"])


def test_unknown_snapshot_and_run():
    assert c.post("/api/run", json={"snapshot": "x"}).status_code == 422
    assert c.get("/api/run/nope/ssp").status_code == 404


def _wait(jid):
    for _ in range(100):
        j = c.get(f"/api/job/{jid}").json()
        if j["state"] == "done":
            return j
        time.sleep(0.05)
    raise AssertionError("job did not finish")


def test_draft_accepted_and_rejected(monkeypatch):
    rid = c.post("/api/run", json={"snapshot": "current"}).json()["id"]
    good = "SC-28 is partially implemented; s3://claims-export fails A06."
    monkeypatch.setattr(gateway, "chat", lambda *a, **k: {"text": good, "tier": "fallback", "model": "m", "ms": 1, "label": ""})
    j = _wait(c.post(f"/api/run/{rid}/draft/SC-28").json()["job"])
    assert j["accepted"] and j["text"] == good
    monkeypatch.setattr(gateway, "chat", lambda *a, **k: {"text": "SC-28 is fully partially implemented", "tier": "fallback", "model": "m", "ms": 1, "label": ""})
    j = _wait(c.post(f"/api/run/{rid}/draft/SC-28").json()["job"])
    assert not j["accepted"] and j["text"] == j["plain"]


def test_draft_without_gateway(monkeypatch):
    rid = c.post("/api/run", json={"snapshot": "current"}).json()["id"]
    monkeypatch.setattr(gateway, "URL", "")
    j = _wait(c.post(f"/api/run/{rid}/draft/AC-6").json()["job"])
    assert not j["accepted"] and j["tier"] == "none"
