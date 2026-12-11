from fastapi.testclient import TestClient

from devsync.api import app
from devsync.sim import World

client = TestClient(app)


def run(w: World, n: int) -> None:
    for _ in range(n):
        w.tick()


def test_deterministic():
    a, b = World(3), World(3)
    for w in (a, b):
        w.command("set_capture_profile", "all", 30)
        run(w, 15)
    assert a.summary() == b.summary()


def test_partition_builds_backlog_then_drains():
    w = World(7)
    w.cut.add("bayview")
    w.command("set_capture_profile", "all", 100)
    run(w, 10)
    bayview = next(r for r in w.summary()["regions"] if r["region"] == "bayview")
    assert bayview["backlog"] > 0 and bayview["online"] == 0
    w.cut.clear()
    run(w, 40)
    assert next(r for r in w.summary()["regions"] if r["region"] == "bayview")["backlog"] == 0


def test_dedupe_prevents_double_apply():
    on, off = World(7, dedupe=True), World(7, dedupe=False)
    for w in (on, off):
        w.command("set_capture_profile", "all", 100)
        run(w, 60)
    assert on.double_applied == 0 and on.dupes_suppressed > 0
    assert off.double_applied > 0


def test_failure_groups_by_cause():
    w = World(7)
    w.command("refresh_metadata_schema", "all", 2)
    run(w, 30)
    causes = {g["cause"] for g in w.summary()["failure_groups"]}
    assert {"ttl_expired", "firmware_too_old"} <= causes


def test_metadata_replayed_after_reconnect():
    w = World(7)
    w.cut.add("cedar-ridge")
    run(w, 20)
    assert w.summary()["metadata_lag"] > 0
    w.cut.clear()
    run(w, 20)
    assert w.replayed > 0


def test_api_flow():
    assert client.get("/health").json()["status"] == "ok"
    client.post("/api/reset", json={})
    assert client.post("/api/command", json={"kind": "bogus"}).status_code == 422
    client.post("/api/command", json={"kind": "set_capture_profile"})
    s = client.post("/api/tick", json={"n": 5}).json()
    assert s["tick"] == 5 and s["commands"][0]["acked"] > 0
    assert client.post("/api/partition", json={"region": "mars", "on": True}).status_code == 422
