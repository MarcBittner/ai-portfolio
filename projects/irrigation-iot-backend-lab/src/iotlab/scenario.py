"""The guided path: register a controller, queue a watering run through the shadow, ingest telemetry (good, duplicate, malformed, unknown device), then fire alarms."""
from __future__ import annotations

import json

from .apigw import invoke
from .infra import review
from .monitoring import evaluate

NOW = 1_800_000_000.0


def run_scenario(store, iot, ctx) -> dict:
    steps = []

    def step(title: str, result) -> None:
        steps.append({"title": title, "result": result})

    def api(method, path, body=None):
        r = invoke(method, path, json.dumps(body) if body is not None else None, ctx)
        return {"status": r["statusCode"], "body": json.loads(r["body"])}

    step("POST /devices (Lambda register_device behind API Gateway)", api("POST", "/devices", {"device_id": "ctrl-backyard", "zones": 4}))
    step("POST /devices again: conflict", api("POST", "/devices", {"device_id": "ctrl-backyard"}))
    step("POST /devices with a bad id: validation", api("POST", "/devices", {"device_id": "Bad ID!"}))
    step("PUT schedule: writes desired state into the Device Shadow", api("PUT", "/devices/ctrl-backyard/schedule", {"zone": 2, "minutes": 15}))
    step("PUT schedule with zone 9: rejected", api("PUT", "/devices/ctrl-backyard/schedule", {"zone": 9, "minutes": 15}))
    iot.publish("$aws/things/ctrl-backyard/shadow/update", {"state": {"reported": {"zones": {"2": {"run_minutes": 15}}}}})
    step("Device reports it is running zone 2: delta clears", iot.shadow("ctrl-backyard"))
    good = {"ts": NOW - 600, "soil_moisture": 31.5, "battery_pct": 64, "flow_lpm": 0.0, "valve_open": False}
    step("MQTT irrigation/ctrl-backyard/telemetry: stored by rule", iot.publish("irrigation/ctrl-backyard/telemetry", good))
    again = iot.publish("irrigation/ctrl-backyard/telemetry", good)
    step("Same message redelivered (QoS 1): idempotent", again | {"rows_stored": len(store.telemetry["ctrl-backyard"])})
    step("Malformed reading: rule errors, lands in dead letters", iot.publish("irrigation/ctrl-backyard/telemetry", {"ts": NOW - 300, "soil_moisture": 140, "battery_pct": 64, "flow_lpm": 0}))
    step("Unregistered device publishes: dead letter", iot.publish("irrigation/ctrl-ghost/telemetry", good))
    iot.publish("irrigation/ctrl-backyard/telemetry", {"ts": NOW - 120, "soil_moisture": 12.0, "battery_pct": 14, "flow_lpm": 3.2, "valve_open": False})
    step("Alarms at 'now' (low battery, stuck valve, dry soil, dead letters)", evaluate(store, NOW, len(iot.dead_letters)))
    step("GET /devices/ctrl-backyard", api("GET", "/devices/ctrl-backyard"))
    step("Unsupported method on /devices", api("PATCH", "/devices"))
    step("Terraform review", review())
    return {"steps": steps}
