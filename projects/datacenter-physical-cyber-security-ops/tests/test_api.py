import time
from pathlib import Path

from fastapi.testclient import TestClient

from dcsec.api import app

c = TestClient(app)
INDEX = Path(__file__).resolve().parents[1] / "src" / "dcsec" / "static" / "index.html"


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
    assert INDEX.read_text(encoding="utf-8").count('class="tryit-b"') == 3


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
    bad = c.post("/api/probe", json={"host": "oh2.site.ops.local", "path": "/doors/status"}).json()
    assert bad["allowed"] is False and "outside" in bad["reason"]
    assert c.post("/api/probe", json={"path": "/bmc/power-cycle", "method": "POST"}).json()["allowed"] is False
    assert c.post("/api/probe", json={"path": "/doors/status"}).json()["allowed"] is True


def test_eval_endpoint():
    e = c.get("/api/eval").json()
    assert e["verify"]["precision"] == 1.0 and e["naive"]["decoys_reported"] == 3


def test_target_route_replays_repro():
    r = c.get("/target/firewall/simulate", params={"src": "203.0.113.9", "dst": "10.30.1.10", "port": 443})
    assert '"verdict":"allow"' in r.text
    assert c.post("/target/bmc/credcheck", params={"id": "bmc-r07", "user": "ADMIN", "pass": "ADMIN"}).status_code == 200


def test_ticket_and_summary_fall_back_offline(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    rid = c.post("/api/runs", json={"delay": 0}).json()["id"]
    d = wait(rid)
    out = c.post(f"/api/runs/{rid}/findings/{d['findings'][0]['id']}/respond").json()
    assert out["tier"] == "offline" and out["text"]
    assert "12 issues confirmed" in c.post(f"/api/runs/{rid}/summary").json()["text"]
