from __future__ import annotations

from conftest import run_line, wait_idle

SAMPLE = {"seq": 1, "ts": "2026-12-19T10:00:00+00:00", "joint_id": "L-W-01-001", "pass_no": 1,
          "amps": 220.0, "volts": 24.0, "wfs": 150.0, "travel": 5.0, "gas_lpm": 16.0}


def sid_of(c):
    return c.cookies["sid"]


def dev(st, name):
    return next(d for d in st["devices"] if d["device"] == name)


def test_clean_run_is_healthy(fresh):
    st = run_line(fresh, 60)
    assert st["stored"] > 300
    assert all(d["status"] == "ok" for d in st["devices"]), [(d["device"], d["status"], d["note"]) for d in st["devices"]]
    assert st["dead_counts"]["open"] == 0


def test_ingest_is_idempotent_over_http(fresh):
    fresh.get("/api/state")
    sid = sid_of(fresh)
    body = {"device_id": "W-01", "schema_version": 1, "samples": [SAMPLE, {**SAMPLE, "seq": 2}]}
    a = fresh.post(f"/api/ingest/{sid}", json=body).json()
    b = fresh.post(f"/api/ingest/{sid}", json=body).json()
    assert (a["accepted"], b["accepted"], b["duplicates"]) == (2, 0, 2)


def test_ingest_unknown_session_and_bad_body(fresh):
    assert fresh.post("/api/ingest/nope", json={"device_id": "W-01", "schema_version": 1, "samples": []}).status_code == 404
    fresh.get("/api/state")
    assert fresh.post(f"/api/ingest/{sid_of(fresh)}", json={"device_id": "W-01"}).status_code == 422


def test_dropped_uplink_shows_a_gap_then_heals_out_of_order(fresh):
    fresh.post("/api/faults", json={"name": "drop", "on": True})
    st = run_line(fresh, 60)
    d = dev(st, "W-03")
    assert d["missing"] == 0 and d["late"] > 0, d


def test_gateway_retries_are_counted_not_stored_twice(fresh):
    fresh.post("/api/faults", json={"name": "dup", "on": True})
    st = run_line(fresh, 40)
    d = dev(st, "W-04")
    assert d["duplicates"] == d["received"] > 0


def test_schema_change_is_quarantined_then_replayed_after_adapter(fresh):
    fresh.post("/api/faults", json={"name": "fw2", "on": True})
    st = run_line(fresh, 40)
    d = dev(st, "W-06")
    assert d["status"] == "schema" and d["received"] == 0 and d["quarantined"] > 20
    stored_before = st["stored"]
    fresh.post("/api/adapters", json={"name": "gas_cfh_to_lpm", "on": True})
    r = fresh.post("/api/deadletter/replay").json()
    assert r["replayed"] == d["quarantined"] and r["still_rejected"] == 0
    st = fresh.get("/api/line").json()
    assert st["stored"] == stored_before + r["replayed"]
    d = dev(st, "W-06")
    assert d["status"] == "ok" and d["quarantined"] == 0 and d["missing"] == 0


def test_glitch_is_quarantined_not_stored(fresh):
    fresh.post("/api/faults", json={"name": "spike", "on": True})
    st = run_line(fresh, 60)
    d = dev(st, "W-02")
    assert d["quarantined"] >= 3
    assert any(x["code"] == "out_of_range" for x in st["dead_letters"])


def test_flowmeter_drift_is_flagged_and_inflates_live_risk(fresh):
    ds = fresh.post("/api/dataset/build").json()
    r = fresh.post("/api/train", json={"dataset_id": ds["id"]}).json()
    assert r["status"] == "candidate"
    fresh.post(f"/api/promote/{r['id']}")
    fresh.post("/api/faults", json={"name": "drift", "on": True})
    st = run_line(fresh, 120)
    assert dev(st, "W-05")["status"] == "drift"
    live = {s["device"]: s for s in fresh.get("/api/live/scores").json()}
    assert live["W-05"]["flagged_share"] > live["W-01"]["flagged_share"]


def test_reset_clears_the_visitors_state(fresh):
    run_line(fresh, 20)
    fresh.post("/api/reset")
    st = fresh.get("/api/line").json()
    assert st["stored"] == 0 and all(d["status"] == "idle" for d in st["devices"])


def test_second_run_while_running_is_refused(fresh):
    assert fresh.post("/api/sim/run", json={"seconds": 60}).status_code == 200
    assert fresh.post("/api/sim/run", json={"seconds": 60}).status_code == 409
    wait_idle(fresh)
