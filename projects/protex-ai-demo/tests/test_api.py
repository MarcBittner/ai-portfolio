import socket
import threading
import time

import pytest
from fastapi.testclient import TestClient

from protex_fleet import data, residency, rollout
from protex_fleet.api import app


@pytest.fixture()
def client():
    return TestClient(app)


def hdr(sid):
    return {"x-session-id": sid}


def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200 and r.json() == {"status": "ok"}


def test_fleet_has_24_sites_in_5_regions(client):
    d = client.get("/api/fleet").json()
    assert len(d["sites"]) == 24
    assert len({s["region"] for s in d["sites"]}) == 5
    assert len(d["regions"]) == 5
    assert sum(1 for s in d["sites"] if s["region"] == "eu-west-1") == 2
    assert len(d["faults"]) == 3
    for s in d["sites"]:
        assert {"streams_up", "cpu_pct", "p95_ms", "upload_success"} <= set(s)


def test_planned_faults_are_visible_in_telemetry(client):
    flap = client.get("/api/fleet/sites/US-E-04").json()["series"]["streams_up"]
    assert min(flap[60:72]) < max(flap)
    disk = client.get("/api/fleet/sites/AP-02").json()["series"]
    assert max(disk["disk_pct"]) == 100.0
    assert min(disk["upload_ok"]) < 0.5


def test_unknown_site_404(client):
    assert client.get("/api/fleet/sites/NOPE").status_code == 404


def test_rollout_halts_at_ring_2_and_rolls_back(client):
    st = client.post("/api/rollout/start", json={"release": "v2.14"}, headers=hdr("a")).json()
    assert st["status"] == "halted_rolled_back"
    assert [r["halt"] for r in st["rings"]] == [False, True]
    assert st["rings"][0]["burn"] < rollout.BURN_HALT <= st["rings"][1]["burn"]
    assert set(st["rollback"]["reverted_sites"]) == set(st["rings"][1]["sites"])
    assert st["rollback"]["post_burn"] < 1
    assert all(v == "v2.13" for v in st["versions"].values())
    assert st["evidence"]["worst_group"] == "edge-b"
    assert st["evidence"]["budget_burned_pct"] > 0
    assert len(st["evidence"]["traces"]) == 2


def test_clean_release_promotes_to_all(client):
    st = client.post("/api/rollout/start", json={"release": "v2.15"}, headers=hdr("b")).json()
    assert st["status"] == "completed"
    assert len(st["rings"]) == 3 and not any(r["halt"] for r in st["rings"])
    assert all(v == "v2.15" for v in st["versions"].values())


def test_unknown_release_404(client):
    assert client.post("/api/rollout/start", json={"release": "v9"}).status_code == 404


def test_ring_plan_canary_clean_ring2_has_regressing_type():
    plan = rollout.ring_plan()
    assert len(plan[0][1]) == 2 and len(plan[1][1]) == 5 and len(plan[2][1]) == 24
    assert {s.type for s in plan[0][1]} == {"edge-a"}
    assert "edge-b" in {s.type for s in plan[1][1]}


def test_halt_is_decided_by_gate_not_summary(client, monkeypatch):
    from protex_fleet import summary

    def boom(_state):
        raise RuntimeError("summary down")

    monkeypatch.setattr(summary, "summarize", boom)
    st = client.post("/api/rollout/start", json={"release": "v2.14"}, headers=hdr("c")).json()
    assert st["status"] == "halted_rolled_back"
    assert st["rings"][1]["halt"] is True


def test_gate_function_is_pure_threshold():
    ok = [rollout.Bake("x", "edge-a", 1000, 3, 900)]
    bad = [rollout.Bake("x", "edge-a", 1000, 40, 900)]
    assert rollout.evaluate_gate(ok).halt is False
    assert rollout.evaluate_gate(bad).halt is True


def test_summary_requires_halted_rollout(client):
    assert client.post("/api/rollout/summary", headers=hdr("d")).status_code == 409
    client.post("/api/rollout/start", json={"release": "v2.15"}, headers=hdr("d"))
    assert client.post("/api/rollout/summary", headers=hdr("d")).status_code == 409


def test_summary_returns_fast_without_gateway(client, monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    client.post("/api/rollout/start", json={"release": "v2.14"}, headers=hdr("e"))
    t0 = time.monotonic()
    r = client.post("/api/rollout/summary", headers=hdr("e"))
    assert time.monotonic() - t0 < 10
    body = r.json()
    assert r.status_code == 200 and body["source"] == "template"
    assert "v2.14" in body["text"] and "edge-b" in body["text"]


def test_summary_never_hangs_on_a_silent_gateway(client, monkeypatch):
    srv = socket.socket()
    srv.bind(("127.0.0.1", 0))
    srv.listen(5)
    stop = threading.Event()
    conns = []

    def accept():
        srv.settimeout(0.2)
        while not stop.is_set():
            try:
                conns.append(srv.accept()[0])
            except OSError:
                pass

    threading.Thread(target=accept, daemon=True).start()
    monkeypatch.setenv("LLM_GATEWAY_URL", f"http://127.0.0.1:{srv.getsockname()[1]}")
    monkeypatch.setenv("PROTEX_SUMMARY_TIMEOUT", "1")
    try:
        client.post("/api/rollout/start", json={"release": "v2.14"}, headers=hdr("f"))
        t0 = time.monotonic()
        body = client.post("/api/rollout/summary", headers=hdr("f")).json()
        assert time.monotonic() - t0 < 10
        assert body["source"] == "template"
    finally:
        stop.set()
        srv.close()


def test_second_session_starts_clean(client):
    client.post("/api/rollout/start", json={"release": "v2.14"}, headers=hdr("s1"))
    client.post("/api/residency/misplace", headers=hdr("s1"))
    s1 = client.get("/api/rollout", headers=hdr("s1")).json()["state"]
    assert s1["status"] == "halted_rolled_back"
    s2 = client.get("/api/rollout", headers=hdr("s2")).json()
    assert s2["state"] is None
    assert client.get("/api/residency", headers=hdr("s2")).json()["green"] is True


def test_reset_clears_session(client):
    client.post("/api/rollout/start", json={"release": "v2.14"}, headers=hdr("r"))
    client.post("/api/reset", headers=hdr("r"))
    assert client.get("/api/rollout", headers=hdr("r")).json()["state"] is None


def test_eu_residency_green_then_red(client):
    g = client.get("/api/residency", headers=hdr("z")).json()
    assert g["green"] and g["eu_clips"] == 2 * residency.CLIPS_PER_SITE
    r = client.post("/api/residency/misplace", headers=hdr("z")).json()
    assert not r["green"] and len(r["violations"]) == 1
    assert r["violations"][0]["stored_in"].endswith("us-east-1")


def test_cost_flags_only_the_disk_fault_day(client):
    flagged = [
        (r["region"], d["day"]) for r in client.get("/api/cost").json()["regions"] for d in r["days"] if d["anomaly"]
    ]
    assert flagged == [("ap-southeast-2", 6)]


def test_region_slo_tiles_healthy_at_baseline():
    tiles = data.region_slo()
    assert len(tiles) == 5 and all(t["status"] == "ok" for t in tiles)


def test_files_shown(client):
    f = client.get("/api/files").json()
    assert "aws_lambda_function" in f["terraform"] and "aws_s3_bucket" in f["terraform"]
    assert "aws_cloudwatch_metric_alarm" in f["terraform"]
    assert "workflow_dispatch" in f["workflow"]


def test_index_served(client):
    r = client.get("/")
    assert r.status_code == 200 and "Independent portfolio demo built for Protex AI" in r.text
