from fastapi.testclient import TestClient

from clusterdesk.api import app
from clusterdesk.engine import World


def ready(*sizes):
    w = World()
    for i, size in enumerate(sizes):
        w.admit(f"c{i}", "aster", size, "1.31.6")
    w.run()
    return w


def ok(w):
    return all(i["ok"] for i in w.invariants())


def test_request_becomes_ready_and_spread_over_racks():
    w = ready(3)
    assert w.clusters["c0"]["phase"] == "Ready"
    assert {w.nodes[n]["rack"] for n in w.held("c0")} == {"r1", "r2", "r3"}
    assert ok(w)


def stalled(checks):
    w = World()
    w.checks = checks
    w.stall_leader()
    w.run()
    return w


def test_stale_leader_write_is_refused():
    w = stalled(True)
    assert w.lease == {"holder": "ctrl-b", "token": 2, "expires": w.lease["expires"]}
    assert any("fencing token 1 is older" in e["text"] for e in w.log)
    assert ok(w)


def test_without_checks_one_node_lands_in_two_clusters():
    assert not stalled(False).invariants()[0]["ok"]


def test_killed_leader_is_replaced_and_work_finishes():
    w = World()
    w.admit("c0", "birch", 4, "1.32.2")
    w.step()
    w.kill_leader()
    w.run()
    w.run()
    assert w.lease["holder"] == "ctrl-b" and w.clusters["c0"]["phase"] == "Ready" and ok(w)


def test_failed_node_is_quarantined_and_replaced():
    w = ready(2)
    bad = sorted(w.held("c0"))[0]
    w.fail_node()
    w.run()
    assert w.nodes[bad]["phase"] == "quarantined" and bad not in w.held("c0")
    assert w.clusters["c0"]["phase"] == "Ready" and len(w.held("c0")) == 2


def test_delete_wipes_before_release():
    w = ready(2)
    nodes = w.held("c0")
    w.delete("c0")
    w.step()
    assert "c0" in w.clusters and all(w.nodes[n]["phase"] == "draining" for n in nodes)
    w.run()
    assert "c0" not in w.clusters and all(w.nodes[n]["wiped"] and w.nodes[n]["phase"] == "free" for n in nodes)


def test_bad_version_rolls_back_at_the_canary():
    w = ready(1, 3)
    w.start_rollout("1.33.0")
    w.run()
    assert w.rollout["state"] == "rolled back"
    assert [c["version"] for c in w.clusters.values()] == ["1.31.6", "1.31.6"]
    assert all(c["phase"] == "Ready" for c in w.clusters.values())


def test_good_version_reaches_every_cluster():
    w = ready(1, 3)
    w.start_rollout("1.32.2")
    w.run()
    assert w.rollout["state"] == "complete" and {w.nodes[n]["version"] for n in w.held("c1")} == {"1.32.2"}


def test_full_fleet_waits_then_continues():
    w = ready(8, 8, 4)
    assert w.clusters["c2"]["phase"] == "Pending"
    w.delete("c0")
    w.run()
    w.run()
    assert w.clusters["c2"]["phase"] == "Ready" and ok(w)


def test_api_names_the_wrong_field_and_bounds_input():
    c = TestClient(app)
    sid = c.post("/api/session").json()["session"]
    r = c.post(f"/api/{sid}/create", json={"name": "Bad Name", "tenant": "aster", "gpuNodes": 99, "version": "1.31.6"})
    assert r.status_code == 422 and [e["field"] for e in r.json()["errors"]] == ["metadata.name", "spec.gpuNodes"]
    assert c.post(f"/api/{sid}/create", json={"name": "a\n", "tenant": "aster", "gpuNodes": 1, "version": "1.31.6"}).status_code == 422
    assert c.post(f"/api/{sid}/create", content=b"x" * 3000).status_code == 413
    assert c.post(f"/api/{sid}/create", content=b"[1]").status_code == 400
    assert c.post("/api/nope/step").status_code == 404


def test_write_on_an_old_read_is_refused():
    w = ready(1)
    node = w.free_nodes()[0]
    assert not w.claim("ctrl-a", w.lease["token"], node, w.nodes[node]["rv"] - 1, "c0")
    assert w.nodes[node]["owners"] == [] and "resourceVersion" in w.log[-1]["text"]
