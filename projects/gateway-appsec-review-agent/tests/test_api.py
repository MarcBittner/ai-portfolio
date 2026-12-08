import time

import pytest
from fastapi.testclient import TestClient

from gateway_appsec.api import app

c = TestClient(app)


def _finish(rid: str, limit: float = 20):
    t = time.time()
    while time.time() - t < limit:
        d = c.get(f"/api/runs/{rid}").json()
        if d["status"] != "running":
            return d
        time.sleep(0.05)
    pytest.fail("run did not finish")


def test_health_and_index():
    assert c.get("/health").json()["ok"] is True
    assert "gateway-appsec-review-agent" in c.get("/").text


def test_run_finishes_with_ranked_findings_and_report():
    rid = c.post("/api/runs", json={"delay": 0}).json()["id"]
    d = _finish(rid)
    assert d["status"] == "done" and d["stats"]["reported"] == 12 and d["stats"]["rejected"] == 3
    assert all(f["poc"] or f["repro"] is None for f in d["findings"])
    md = c.get(f"/api/runs/{rid}/report.md")
    assert md.status_code == 200 and "## 1." in md.text
    assert "def test_access" in c.get(f"/api/runs/{rid}/authz-tests.py").text
    s = c.post(f"/api/runs/{rid}/summary").json()
    assert s["tier"] in ("offline", "fallback", "primary") or s["text"]


def test_kill_endpoint_stops_run():
    rid = c.post("/api/runs", json={"delay": 0.2}).json()["id"]
    time.sleep(0.3)
    assert c.post(f"/api/runs/{rid}/kill").json()["kill"] is True
    d = _finish(rid)
    assert d["status"] == "killed" and d["events"][-1]["type"] == "killed"


def test_naive_mode_and_bad_mode():
    assert c.post("/api/runs", json={"mode": "x"}).status_code == 400
    rid = c.post("/api/runs", json={"mode": "naive", "delay": 0}).json()["id"]
    assert _finish(rid)["stats"]["reported"] == 15


def test_probe_blocks_out_of_scope():
    assert c.post("/api/probe", json={"host": "billing.sample.internal", "path": "/x"}).json()["allowed"] is False
    assert c.post("/api/probe", json={"path": "/internal/metrics"}).json()["allowed"] is False
    assert c.post("/api/probe", json={"kind": "file", "path": "../../etc/passwd"}).json()["allowed"] is False
    assert c.post("/api/probe", json={"kind": "file", "path": "auth.py"}).json()["allowed"] is True
    ok = c.post("/api/probe", json={"path": "/v1/models"}).json()
    assert ok["allowed"] and ok["status"] == 200


def test_target_replay_reproduces_poc():
    r = c.post("/target/key/generate", headers={"authorization": "Bearer sk-team-a-7f3c"},
               json={"team": "team-a", "role": "admin"})
    assert r.status_code == 200 and r.json()["role"] == "admin"
    assert c.get("/target/key/generate").status_code in (404, 401)


def test_eval_endpoint():
    e = c.get("/api/eval").json()
    assert e["verify"]["gate_pass"] and e["naive"]["decoys_reported"] == 3


def test_unknown_run_404():
    assert c.get("/api/runs/nope").status_code == 404
