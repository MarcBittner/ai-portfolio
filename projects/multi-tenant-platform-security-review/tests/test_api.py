import time

from fastapi.testclient import TestClient

from platsec.api import app

c = TestClient(app)


def wait(rid):
    for _ in range(300):
        d = c.get(f"/api/runs/{rid}").json()
        if d["status"] != "running":
            return d
        time.sleep(0.02)
    raise AssertionError("run did not finish")


def test_health_and_index():
    assert c.get("/health").json()["ok"] is True
    assert "Try this" in c.get("/").text


def test_run_roundtrip():
    rid = c.post("/api/runs", json={"delay": 0}).json()["id"]
    d = wait(rid)
    assert d["status"] == "done" and d["stats"]["verified"] == 12 and d["stats"]["rejected"] == 3
    assert {f["status"] for f in d["findings"]} == {"verified", "rejected"}


def test_kill_endpoint():
    rid = c.post("/api/runs", json={"delay": 0.05}).json()["id"]
    time.sleep(0.3)
    c.post(f"/api/runs/{rid}/kill")
    assert wait(rid)["status"] == "killed"


def test_probe_scope():
    bad = c.post("/api/probe", json={"host": "prod-eu.sandbox.local", "path": "/k8s/pods"}).json()
    assert bad["allowed"] is False and "outside" in bad["reason"]
    assert c.post("/api/probe", json={"path": "/vault/kms/keys"}).json()["allowed"] is False
    assert c.post("/api/probe", json={"path": "/k8s/pods"}).json()["allowed"] is True


def test_eval_endpoint():
    e = c.get("/api/eval").json()
    assert e["verify"]["precision"] == 1.0 and e["naive"]["decoys_reported"] == 3


def test_target_route_replays_repro():
    r = c.get("/target/k8s/pods/build-agent")
    assert '"privileged": true' in r.text


def test_explain_falls_back_offline(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    rid = c.post("/api/runs", json={"delay": 0}).json()["id"]
    d = wait(rid)
    fid = d["findings"][0]["id"]
    out = c.post(f"/api/runs/{rid}/findings/{fid}/explain").json()
    assert out["tier"] == "offline" and out["text"]
    s = c.post(f"/api/runs/{rid}/summary").json()
    assert "12 issues confirmed" in s["text"]


def test_threatmodel_endpoints():
    rid = c.post("/api/runs", json={"delay": 0}).json()["id"]
    wait(rid)
    tm = c.get(f"/api/runs/{rid}/threatmodel").json()
    assert tm["confirmed"] > 0
    n = c.post(f"/api/runs/{rid}/threatmodel/narrate").json()
    assert n["tier"] and n["text"]
