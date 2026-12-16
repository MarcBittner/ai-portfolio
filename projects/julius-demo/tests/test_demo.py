import pytest
from fastapi.testclient import TestClient

from julius_fleet import sim
from julius_fleet.api import CLUSTERS, app
from julius_fleet.sim import Cluster

client = TestClient(app)


@pytest.fixture
def h(request):
    key = f"t-{request.node.name}"
    CLUSTERS.pop(key, None)
    return {"X-Cluster": key}


def test_health_and_page_has_three_screens():
    assert client.get("/health").json()["ok"] is True
    html = client.get("/").text
    for screen in ("fleet", "isolation", "ops"):
        assert f'data-screen="{screen}"' in html
    assert "simulation" in html


def test_fleet_screen_seeded_with_banner_and_constants(h):
    s = client.get("/api/state", headers=h).json()
    assert s["banner"]["id"] == "wp-004"
    assert "pre-run example (wp-004)" in s["banner"]["text"]
    assert len(s["hosts"]) == 4 and s["constants"]["tenants"] == ["tenant-a", "tenant-b", "tenant-c"]
    assert s["constants"]["warm_ms"] == 70
    assert s["constants"]["cold"]["python-slim"] == {
        "pull": 1600, "runtime": 500, "mount": 300, "total": 2400,
    }
    assert s["config"]["pool_target"] == 20 and s["constants"]["reaper_idle_s"] == 600
    assert s["counts"]["running"] > 50 and s["narration"].startswith("Pre-run example wp-004")
    assert {c["name"] for c in s["recent"][0]["parts"]} <= {
        "claim", "network attach", "queue wait", "image pull", "runtime", "mount",
    }


def test_fleet_burst_changes_state_and_clears_banner(h):
    before = client.get("/api/state", headers=h).json()
    r = client.post("/api/scenario/burst200", headers=h).json()
    after = r["state"]
    assert after["banner"] is None and before["banner"] is not None
    assert after["counts"]["running"] > before["counts"]["running"]
    assert "Burst of 200" in r["narration"] and "refused by the fair-use limiter" in r["narration"]
    ops = client.get("/api/ops", headers=h).json()
    assert ops["slo"]["cold"] > 50 and ops["slo"]["p95"] > ops["slo"]["target_ms"]


def test_warm_start_is_70ms_and_cold_is_2400(h):
    c = Cluster()
    first = c.start("tenant-a")["session"]
    assert first["from"] == "warm" and first["start_ms"] == 70
    for _ in range(sim.SLIM_TARGET + 5):
        c.start("tenant-a" if c.buckets["tenant-a"]["tokens"] >= 1 else "tenant-b")
    cold = [s for s in c.sessions.values() if s["from"] == "cold" and s["cls"] == "python-slim"]
    assert cold and min(s["start_ms"] for s in cold) == 2400
    assert {p["name"] for p in cold[0]["parts"]} >= {"image pull", "runtime", "mount"}


def test_host_failure_reschedules_and_host_takes_no_new_work(h):
    client.post("/api/scenario/host-failure", headers=h)
    s = client.get("/api/state", headers=h).json()
    down = [x for x in s["hosts"] if not x["healthy"]]
    assert len(down) == 1 and down[0]["running"] == 0 and down[0]["warm"]["python-slim"] == 0
    for _ in range(10):
        client.post("/api/start", json={"tenant": "tenant-b"}, headers=h)
    s2 = client.get("/api/state", headers=h).json()
    assert [x for x in s2["hosts"] if x["id"] == down[0]["id"]][0]["running"] == 0
    audit = client.get("/api/ops?limit=500", headers=h).json()["audit"]["rows"]
    assert any(r["action"] == "session.reschedule" for r in audit)
    assert any(r["action"] == "host.fail" for r in audit)
    up = client.post(f"/api/host/{down[0]['id']}/recover", headers=h).json()["state"]
    assert all(x["healthy"] for x in up["hosts"])


def test_reaper_removes_idle_sessions_after_ten_minutes(h):
    before = client.get("/api/state", headers=h).json()["counts"]["running"]
    r = client.post("/api/advance", json={"seconds": 1200}, headers=h).json()
    assert r["result"]["reaped"] > 0
    assert r["state"]["counts"]["running"] < before
    rows = client.get("/api/ops?decision=allow", headers=h).json()["audit"]["rows"]
    assert any(x["actor"] == "reaper" and x["reason"] == "idle 10 min" for x in rows)


def test_isolation_matrix_denied_then_leaks_when_off(h):
    d = client.get("/api/isolation", headers=h).json()
    cross = [m for m in d["matrix"] if m["src"] != m["dst"]]
    assert len(d["matrix"]) == 9 and all(m["state"] == "denied" for m in cross)
    assert d["leaks"] == 0 and "default-deny-egress" in d["policies"][0]["netpol"]
    assert "matchName: pypi.org" in d["policies"][0]["cilium"]
    off = client.post("/api/isolation", json={"enabled": False}, headers=h).json()
    assert off["leaks"] == 6 and all(m["state"] == "leak" for m in off["matrix"] if m["src"] != m["dst"])
    assert "isolation control is OFF" in off["policies"][0]["netpol"]
    back = client.post("/api/isolation", json={"enabled": True}, headers=h).json()
    assert back["leaks"] == 0


def test_probe_decisions_and_metadata_always_blocked(h):
    def p(tenant, dest):
        return client.post("/api/probe", json={"tenant": tenant, "dest": dest}, headers=h).json()

    assert p("tenant-b", "pypi.org")["allowed"] is True
    assert p("tenant-b", "evil.example")["allowed"] is False
    assert p("tenant-a", "tenant-b")["allowed"] is False
    assert p("tenant-b", "warehouse.tenant-c.example")["allowed"] is False
    client.post("/api/isolation", json={"enabled": False}, headers=h)
    assert p("tenant-a", "tenant-b")["allowed"] is True
    assert p("tenant-a", "169.254.169.254")["allowed"] is False
    assert client.post("/api/probe", json={"tenant": "nope", "dest": "x"}, headers=h).status_code == 422


def test_ops_screen_lands_healthy_with_slo_met(h):
    o = client.get("/api/ops", headers=h).json()
    slo = o["slo"]
    assert slo["target_ms"] == 150 and slo["starts"] >= 60
    assert slo["p95"] <= slo["target_ms"] and slo["budget_used_pct"] < 100
    assert slo["burn_rate"] < 1 and slo["status"] == "ok" and slo["failed"] == 0
    assert o["cost"]["usd_per_1k_sessions"] > 0
    assert o["audit"]["total"] >= 60 and len(o["audit"]["rows"]) == 60
    row = o["audit"]["rows"][0]
    assert {"actor", "action", "tenant", "host", "decision", "reason"} <= set(row)
    lim = {r["tenant"]: r for r in o["rate_limits"]}
    assert all(r["rate_limited"] == 0 and r["no_capacity"] == 0 for r in lim.values())
    assert "SLO is met" in client.get("/api/state", headers=h).json()["narration"]


def test_incident_scenarios_breach_the_slo_and_fill_the_deny_audit(h):
    client.post("/api/scenario/burst200", headers=h)
    o = client.get("/api/ops", headers=h).json()
    assert o["slo"]["p95"] > o["slo"]["target_ms"] and o["slo"]["budget_used_pct"] > 100
    assert o["slo"]["status"] in ("warn", "page")
    denied = client.get("/api/ops?decision=deny&tenant=tenant-c", headers=h).json()["audit"]
    assert denied["matched"] > 0
    assert all(r["decision"] == "deny" and r["tenant"] == "tenant-c" for r in denied["rows"])


def test_isolation_probe_bar_shows_a_ready_state_before_any_probe():
    html = client.get("/").text
    assert 'id="p-out" class="narr">Ready:' in html


def test_noisy_tenant_is_limited_without_starving_others(h):
    client.post("/api/scenario/noisy-tenant", headers=h)
    lim = {r["tenant"]: r for r in client.get("/api/ops", headers=h).json()["rate_limits"]}
    assert lim["tenant-c"]["rate_limited"] > 90
    assert lim["tenant-a"]["rate_limited"] == 0 and lim["tenant-b"]["rate_limited"] == 0


def test_token_bucket_refills_with_the_virtual_clock():
    c = Cluster()
    c.reset()
    c.pool_target = 0
    for _ in range(sim.LIMIT_BURST + 20):
        c.start("tenant-b")
    assert c.start("tenant-b")["ok"] is False
    c.advance(5)
    assert c.start("tenant-b")["ok"] is True


def test_config_toggles_change_cost_and_boot_time(h):
    base = client.get("/api/ops", headers=h).json()["cost"]
    client.post("/api/config", json={"spot": True}, headers=h)
    spot = client.get("/api/ops", headers=h).json()["cost"]
    assert spot["usd_per_1k_sessions"] < base["usd_per_1k_sessions"]
    client.post("/api/config", json={"spot": True, "rightsize": True, "pool_target": 12}, headers=h)
    ex = client.get("/api/export", headers=h).json()
    assert "target: 12" in ex["helm"] and "coldBootMs: 2760" in ex["helm"]
    assert 'capacity_type   = "SPOT"' in ex["terraform"] and "m6i.large" in ex["terraform"]
    assert "idleTimeoutSeconds: 600" in ex["helm"]


def test_reset_restores_the_seed(h):
    seeded = client.get("/api/state", headers=h).json()
    client.post("/api/scenario/burst200", headers=h)
    r = client.post("/api/reset", headers=h).json()
    assert r["banner"] is not None
    assert r["counts"] == seeded["counts"] and r["now_ms"] == seeded["now_ms"]


def test_clusters_are_independent():
    a, b = {"X-Cluster": "iso-a"}, {"X-Cluster": "iso-b"}
    client.post("/api/reset", headers=a)
    client.post("/api/reset", headers=b)
    client.post("/api/scenario/burst200", headers=a)
    assert client.get("/api/state", headers=b).json()["banner"] is not None
    assert client.get("/api/state", headers=a).json()["banner"] is None


def test_bad_inputs_are_refused(h):
    assert client.post("/api/scenario/nope", headers=h).status_code == 404
    assert client.post("/api/start", json={"tenant": "zzz"}, headers=h).status_code == 422
    assert client.post("/api/host/h9/fail", headers=h).status_code == 404
