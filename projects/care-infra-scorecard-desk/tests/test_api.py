import time

from fastapi.testclient import TestClient

from cisd import api, gateway

c = TestClient(api.app)


def done(job):
    for _ in range(100):
        r = c.get(f"/api/job/{job}").json()
        if r["state"] == "done":
            return r
        time.sleep(0.02)
    raise AssertionError("job did not finish")


def stub(text, tier="fallback"):
    return lambda *a, **k: {"text": text, "tier": tier, "label": "x", "model": "m", "ms": 1}


def test_pages():
    assert c.get("/health").status_code == 200
    assert "infrastructure scorecard" in c.get("/").text
    assert len(c.get("/api/state").json()["incidents"]) == 8
    assert c.get("/api/check").json()["gate"]


def test_read_agree_disagree_offline_and_error(monkeypatch):
    monkeypatch.setattr(gateway, "chat", stub("capacity"))
    assert done(c.post("/api/read/I1").json()["job"])["label"] == "capacity"
    assert done(c.post("/api/read/I2").json()["job"])["label"] is None
    monkeypatch.setattr(gateway, "chat", stub("whatever", "offline"))
    r = done(c.post("/api/read/I1").json()["job"])
    assert r["status"] == "rules only" and "offline" in r["note"]

    def boom(*a, **k):
        raise RuntimeError("down")

    monkeypatch.setattr(gateway, "chat", boom)
    assert done(c.post("/api/read/I1").json()["job"])["label"] == "capacity"
    assert c.post("/api/read/zz").status_code == 404


def test_plan_memo_approve(monkeypatch):
    labels = {f"I{n}": "capacity" for n in range(1, 9)}
    assert c.post("/api/plan", json={"labels": labels}).json()["items"]
    monkeypatch.setattr(gateway, "chat", stub("Trust me, 999 times."))
    r = done(c.post("/api/memo/R1", json={"labels": labels}).json()["job"])
    assert r["accepted"] is False
    assert c.post("/api/approve", json={"labels": {}}).json()["approved"] is False
    ok = c.post("/api/approve", json={"labels": labels, "weeks": 50, "accepted": {"R3": "Marek"}}).json()
    assert ok["approved"] and "OperatingPlan" in ok["yaml"]
