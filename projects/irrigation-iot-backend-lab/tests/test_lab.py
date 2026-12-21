import json

import pytest
from fastapi.testclient import TestClient

from iotlab import infra, monitoring
from iotlab.api import app, build
from iotlab.apigw import invoke
from iotlab.iot import shadow_delta, topic_matches


@pytest.fixture
def world():
    return build()


def call(ctx, method, path, body=None):
    r = invoke(method, path, json.dumps(body) if body is not None else None, ctx)
    return r["statusCode"], json.loads(r["body"])


def test_topic_filters():
    assert topic_matches("irrigation/+/telemetry", "irrigation/a/telemetry")
    assert not topic_matches("irrigation/+/telemetry", "irrigation/a/b/telemetry")
    assert topic_matches("irrigation/#", "irrigation/a/b/c")
    assert not topic_matches("irrigation/+", "irrigation")


def test_shadow_delta_nested():
    assert shadow_delta({"zones": {"2": {"m": 15}}, "x": 1}, {"zones": {"2": {"m": 10}}, "x": 1}) == {"zones": {"2": {"m": 15}}}


def test_register_validates_and_conflicts(world):
    _, _, ctx = world
    assert call(ctx, "POST", "/devices", {"device_id": "Bad ID"})[0] == 400
    assert call(ctx, "POST", "/devices", {"device_id": "ctrl-1"})[0] == 201
    assert call(ctx, "POST", "/devices", {"device_id": "ctrl-1"})[0] == 409


def test_schedule_sets_desired_then_delta_clears(world):
    _, iot, ctx = world
    call(ctx, "POST", "/devices", {"device_id": "ctrl-1", "zones": 3})
    assert call(ctx, "PUT", "/devices/ctrl-1/schedule", {"zone": 4, "minutes": 5})[0] == 422
    assert call(ctx, "PUT", "/devices/ctrl-1/schedule", {"zone": 2, "minutes": 5})[0] == 202
    assert iot.shadow("ctrl-1")["state"]["delta"] == {"zones": {"2": {"run_minutes": 5}}}
    iot.publish("$aws/things/ctrl-1/shadow/update", {"state": {"reported": {"zones": {"2": {"run_minutes": 5}}}}})
    assert iot.shadow("ctrl-1")["state"]["delta"] == {}


def test_routing_errors(world):
    _, _, ctx = world
    assert call(ctx, "GET", "/nope")[0] == 404
    assert call(ctx, "PATCH", "/devices")[0] == 405
    assert call(ctx, "GET", "/devices/ghost")[0] == 404


def test_telemetry_idempotent_and_dead_letters(world):
    store, iot, ctx = world
    call(ctx, "POST", "/devices", {"device_id": "ctrl-1"})
    msg = {"ts": 100, "soil_moisture": 30, "battery_pct": 80, "flow_lpm": 0}
    iot.publish("irrigation/ctrl-1/telemetry", msg)
    iot.publish("irrigation/ctrl-1/telemetry", msg)
    assert len(store.telemetry["ctrl-1"]) == 1
    iot.publish("irrigation/ctrl-1/telemetry", {**msg, "ts": 101, "soil_moisture": 140})
    iot.publish("irrigation/ghost/telemetry", msg)
    assert len(iot.dead_letters) == 2 and len(store.telemetry["ctrl-1"]) == 1


def test_alarms(world):
    store, iot, ctx = world
    call(ctx, "POST", "/devices", {"device_id": "ctrl-1"})
    call(ctx, "POST", "/devices", {"device_id": "ctrl-2"})
    iot.publish("irrigation/ctrl-1/telemetry", {"ts": 1000, "soil_moisture": 40, "battery_pct": 10, "flow_lpm": 2.0, "valve_open": False})
    names = {(a["alarm"], a["device"]) for a in monitoring.evaluate(store, 1100)}
    assert names == {("battery-low", "ctrl-1"), ("valve-stuck-open", "ctrl-1"), ("device-offline", "ctrl-2")}
    assert ("device-offline", "ctrl-1") in {(a["alarm"], a["device"]) for a in monitoring.evaluate(store, 5000)}


def test_terraform_matches_app():
    assert infra.review()["problems"] == []


def test_terraform_review_catches_drift(tmp_path):
    for f in infra.tf_dir().glob("*.tf"):
        text = f.read_text().replace("threshold           = 20", "threshold           = 30")
        (tmp_path / f.name).write_text(text)
    assert any("battery-low" in p for p in infra.review(tmp_path)["problems"])


def test_http_scenario_and_health():
    c = TestClient(app)
    assert c.get("/health").json() == {"ok": True}
    steps = c.post("/scenario").json()["steps"]
    assert len(steps) >= 12
    assert c.get("/api/devices/ctrl-backyard").status_code == 200
    assert c.post("/iot/publish", json={"topic": 1}).status_code == 422
    assert "<title>" in c.get("/").text
