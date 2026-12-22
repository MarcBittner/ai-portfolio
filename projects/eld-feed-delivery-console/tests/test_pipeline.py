import pytest
from fastapi.testclient import TestClient

from eldhub import adapters, db, delivery, pipeline, sim
from eldhub.api import app

client = TestClient(app)


@pytest.fixture(autouse=True)
def fresh():
    db.reset()


def status():
    return client.get("/api/status").json()


def fixed_spec():
    spec = {**sim.DRAFT, "speed_unit": "mps"}
    spec["duty_codes"] = {**spec["duty_codes"], "SLEEPER": "sleeper"}
    return spec


def test_three_providers_normalize_to_the_same_units():
    rl = adapters.normalize(sim.SPECS["RoadLog"], {"id": "1", "fleet": "f", "truck": "t",
                            "ts": "2026-01-05T10:00:00-05:00", "lat": 34, "lng": -118, "mph": 62, "odo_mi": 1000,
                            "hos": "D"})
    hs = adapters.normalize(sim.SPECS["HaulSense"], {"messageId": "1", "account": {"name": "f"},
                            "asset": {"unit": "t", "odometerMeters": 1609344}, "epochMillis": 1767625200000,
                            "dutyStatus": 3, "gps": {"latitude": 34, "longitude": -118, "speedKph": 99.779}})
    for key in ("recorded_at", "speed_mph", "odometer_miles", "duty_status"):
        assert rl[key] == hs[key]


def test_redelivery_is_counted_and_not_stored_twice():
    calls = sim.burst(200, seed=3)
    with db.connect() as c:
        first = pipeline.accept(c, calls)
    with db.connect() as c:
        again = pipeline.accept(c, calls)
    assert first["duplicates"] == len(calls) - first["stored"] > 0
    assert again["stored"] == 0


def test_every_stored_event_is_accounted_for_and_delivered_once():
    client.post("/api/burst")
    pipeline.drain()
    s = status()
    led = s["ledger"]
    assert led["queued"] == 0 and led["stored"] == led["normalized"] + led["held"]
    reasons = {h["reason"] for h in s["held"]}
    assert "no published adapter for NorthAxle" in reasons and "lat out of range: 412" in reasons
    assert all(sub["pending"] == 0 and sub["dead"] == 0 and sub["alert"] is None for sub in s["subscribers"])


def test_a_customer_only_receives_carriers_that_opted_in():
    client.post("/api/burst")
    pipeline.drain()
    with db.connect() as c:
        got = c.execute("SELECT DISTINCT r.carrier FROM deliveries d JOIN readings r USING (event_id) "
                        "WHERE d.subscriber='Quickpay Factoring'").fetchall()
    assert [g["carrier"] for g in got] == ["Juniper Freight"]


def test_a_crashed_worker_loses_nothing():
    out = client.post("/api/crash-worker").json()
    assert out["queued_before"] == out["queued_after"] > 0
    with db.connect() as c:
        assert c.execute("SELECT count(*) AS n FROM readings").fetchone()["n"] == 0
    pipeline.drain()
    assert status()["ledger"]["queued"] == 0


def test_an_adapter_publishes_only_when_the_samples_pass_and_then_replays_held_events():
    client.post("/api/burst")
    pipeline.drain()
    held = next(p for p in status()["providers"] if p["provider"] == "NorthAxle")["held"]
    bad = client.post("/api/adapters/NorthAxle/publish", json={"spec": sim.DRAFT})
    assert bad.status_code == 409 and "sample payloads fail" in bad.json()["detail"]
    wrong_unit = {**fixed_spec(), "speed_unit": "mph"}
    errors = client.post("/api/adapters/NorthAxle/test", json={"spec": wrong_unit}).json()["results"]
    assert all("the truck reported" in e["error"] for e in errors)
    assert client.post("/api/adapters/NorthAxle/publish", json={"spec": fixed_spec()}).json()["replayed"] == held > 0
    pipeline.drain()
    assert next(p for p in status()["providers"] if p["provider"] == "NorthAxle")["held"] == 0


def test_a_spec_without_a_required_field_is_refused():
    spec = {**sim.DRAFT, "fields": {"event_id": "uid"}}
    r = client.post("/api/adapters/NorthAxle/test", json={"spec": spec})
    assert r.status_code == 422 and "no source path" in r.json()["detail"]


def test_a_failing_endpoint_retries_then_dead_letters_then_replays(monkeypatch):
    monkeypatch.setattr(delivery, "BACKOFF_SECONDS", (0, 0, 0))
    client.post("/api/subscribers/Quickpay Factoring/mode", json={"mode": "failing"})
    client.post("/api/burst")
    pipeline.drain()
    sub = next(s for s in status()["subscribers"] if s["name"] == "Quickpay Factoring")
    assert sub["dead"] > 0 and sub["delivered"] == 0 and sub["alert"].startswith("Page")
    with db.connect() as c:
        assert c.execute("SELECT DISTINCT attempts FROM deliveries WHERE status='dead'").fetchall() == [{"attempts": 4}]
    client.post("/api/subscribers/Quickpay Factoring/mode", json={"mode": "healthy"})
    assert client.post("/api/subscribers/Quickpay Factoring/replay").json()["replayed"] == sub["dead"]
    pipeline.drain()
    after = next(s for s in status()["subscribers"] if s["name"] == "Quickpay Factoring")
    assert after["dead"] == 0 and after["delivered"] == sub["dead"]


def test_the_receiver_rejects_a_wrong_signature():
    sub = {"mode": "healthy", "secret": "s"}
    assert delivery.receive(sub, b"{}", delivery.sign("s", b"{}")) == 200
    assert delivery.receive(sub, b"{}", delivery.sign("other", b"{}")) == 401


def test_a_webhook_call_is_accepted_even_when_the_payload_is_unreadable():
    r = client.post("/api/webhooks/RoadLog", json={"nonsense": True})
    assert r.status_code == 202 and r.json()["stored"] == 1
    pipeline.drain()
    assert status()["held"][0]["reason"] == "missing hos"
    assert client.post("/api/webhooks/Nobody", json={}).status_code == 404
