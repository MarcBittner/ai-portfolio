import copy

import pytest
from fastapi.testclient import TestClient

from gpufleet import audit, schedule, state
from gpufleet.api import app
from gpufleet.fleet import build_fleet, workloads


@pytest.fixture(autouse=True)
def fresh():
    state.reset()


def test_no_spot_for_non_spot_workloads():
    nodes = build_fleet()
    schedule.place(nodes, workloads())
    spot_pods = {p.rsplit("-", 1)[0] for n in nodes if n.capacity == "spot" for p in n.pods}
    non_spot = {w.id for w in workloads() if not w.spot_ok}
    assert spot_pods
    assert not spot_pods & non_spot


def test_vram_and_region_respected():
    nodes = build_fleet()
    schedule.place(nodes, workloads())
    by = {w.id: w for w in workloads()}
    for n in nodes:
        for p in n.pods:
            w = by[p.rsplit("-", 1)[0]]
            assert n.vram >= w.min_vram and n.region in w.regions


def test_70b_lands_only_on_80gb_cards():
    nodes = build_fleet()
    schedule.place(nodes, workloads())
    homes = {n.gpu for n in nodes if any(p.startswith("chat-70b") for p in n.pods)}
    assert homes == {"h100-80"}


def test_cost_placement_beats_spread_baseline():
    res = schedule.compare(build_fleet(), workloads())
    assert res["placement"]["unplaced"] == []
    assert res["cost_per_gpu_hr_saved_pct"] > 20


def test_no_node_oversubscribed():
    nodes = build_fleet()
    schedule.place(nodes, workloads())
    assert all(n.used <= n.gpus for n in nodes)


def test_eu_reclaim_strands_eu_pinned_service():
    res = schedule.preempt(copy.deepcopy(build_fleet()), workloads(), "eu-west")
    assert {u["workload"] for u in res["unplaced"]} == {"rerank"}
    assert res["displaced_pods"]


def test_audit_finds_planted_node_faults():
    found = {f["id"]: f for f in audit.findings(build_fleet())}
    assert found["F-REBAR"]["nodes"] == ["sfo-rack-03"]
    assert found["F-P2P"]["nodes"] == ["sfo-rack-05"]
    assert found["F-DRIVER"]["nodes"] == ["dal-rack-02"]
    assert found["F-DISK"]["nodes"] == ["dal-rack-04"]
    assert sorted(found["F-KERNEL"]["nodes"]) == ["dal-rack-03", "sfo-rack-06"]


def test_fleetwide_change_refused_then_canary_allowed():
    c = TestClient(app)
    assert c.post("/api/findings/F-ROLL/approve", json={}).status_code == 409
    r = c.post("/api/findings/F-ROLL/approve", json={"canary": True})
    assert r.status_code == 200 and r.json()["pct"] <= 25


def test_apply_refused_before_approval_and_fixes_node_after():
    c = TestClient(app)
    assert c.post("/api/findings/F-KERNEL/apply").status_code == 409
    assert c.post("/api/findings/F-KERNEL/approve", json={}).status_code == 200
    assert c.post("/api/findings/F-KERNEL/apply").status_code == 200
    ids = [f["id"] for f in c.get("/api/findings").json()["findings"]]
    assert "F-KERNEL" not in ids
    assert [e["event"] for e in c.get("/api/log").json()["log"]] == ["approved", "applied (simulated)"]


def test_driver_bump_canary_does_not_raise_drift_finding():
    c = TestClient(app)
    c.post("/api/findings/F-ROLL/approve", json={"canary": True})
    c.post("/api/findings/F-ROLL/apply")
    ids = {f["id"] for f in c.get("/api/findings").json()["findings"]}
    assert "F-ROLL" in ids
    assert audit.NEW_DRIVER


def test_manifest_requests_gpus_and_blocks_spot_for_latency_services():
    c = TestClient(app)
    y = c.get("/api/manifest/chat-8b").json()["yaml"]
    assert "nvidia.com/gpu: 1" in y and "NotIn" in y and "maxUnavailable: 0" in y
    assert "tolerations: []" in y
    assert c.get("/api/manifest/nope").status_code == 404


def test_health_and_ui():
    c = TestClient(app)
    assert c.get("/health").json()["status"] == "ok"
    assert "GPU fleet placement desk" in c.get("/").text
