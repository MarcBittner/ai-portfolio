"""Lambda handlers: handler(event, context) -> response, the same signature AWS invokes.

API handlers take an API Gateway proxy event and return {statusCode, headers, body}; the telemetry handler takes an IoT rule event.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Any

from .iot import IotCore
from .store import Store

DEVICE_ID = re.compile(r"^[a-z0-9-]{3,40}$")


@dataclass
class Context:
    store: Store
    iot: IotCore
    request_id: str = "local"


def _resp(status: int, body: Any) -> dict:
    return {"statusCode": status, "headers": {"content-type": "application/json"}, "body": json.dumps(body)}


def _json(event: dict) -> dict | None:
    try:
        v = json.loads(event.get("body") or "{}")
    except json.JSONDecodeError:
        return None
    return v if isinstance(v, dict) else None


def list_devices(event: dict, ctx: Context) -> dict:
    rows = []
    for d in ctx.store.devices.values():
        last = ctx.store.telemetry[d["device_id"]][-1] if ctx.store.telemetry[d["device_id"]] else None
        rows.append({**d, "last_telemetry": last, "shadow_version": ctx.iot.shadow(d["device_id"])["version"]})
    return _resp(200, {"devices": rows})


def register_device(event: dict, ctx: Context) -> dict:
    body = _json(event)
    if body is None or not DEVICE_ID.match(str(body.get("device_id", ""))):
        return _resp(400, {"error": "device_id must be 3-40 chars of a-z, 0-9, '-'"})
    if body["device_id"] in ctx.store.devices:
        return _resp(409, {"error": "device already registered"})
    item = {"device_id": body["device_id"], "zones": int(body.get("zones", 4)), "firmware": body.get("firmware", "1.0.0")}
    ctx.store.put_device(item)
    ctx.iot.publish(f"$aws/things/{item['device_id']}/shadow/update", {"state": {"reported": {"firmware": item["firmware"], "zones": item["zones"]}}})
    return _resp(201, item)


def get_device(event: dict, ctx: Context) -> dict:
    did = event["pathParameters"]["device_id"]
    if did not in ctx.store.devices:
        return _resp(404, {"error": "unknown device"})
    return _resp(200, {**ctx.store.devices[did], "shadow": ctx.iot.shadow(did), "telemetry": ctx.store.telemetry[did][-10:]})


def put_schedule(event: dict, ctx: Context) -> dict:
    did = event["pathParameters"]["device_id"]
    if did not in ctx.store.devices:
        return _resp(404, {"error": "unknown device"})
    body = _json(event)
    if body is None:
        return _resp(400, {"error": "body must be a JSON object"})
    zone, minutes = body.get("zone"), body.get("minutes")
    if not isinstance(zone, int) or not 1 <= zone <= ctx.store.devices[did]["zones"]:
        return _resp(422, {"error": f"zone must be 1..{ctx.store.devices[did]['zones']}"})
    if not isinstance(minutes, int) or not 0 <= minutes <= 120:
        return _resp(422, {"error": "minutes must be 0..120"})
    ctx.store.schedules[did] = {"zone": zone, "minutes": minutes}
    ctx.iot.publish(f"$aws/things/{did}/shadow/update", {"state": {"desired": {"zones": {str(zone): {"run_minutes": minutes}}}}})
    return _resp(202, {"accepted": True, "shadow": ctx.iot.shadow(did)})


def ingest_telemetry(event: dict, ctx: Context) -> dict:
    """IoT rule target: SELECT * FROM 'irrigation/+/telemetry'. Idempotent on (device_id, ts), rejects unknown devices and malformed readings."""
    did = event["topic"].split("/")[1]
    p = event["payload"]
    if did not in ctx.store.devices:
        raise ValueError(f"telemetry from unregistered device {did}")
    for key in ("ts", "soil_moisture", "battery_pct", "flow_lpm"):
        if not isinstance(p.get(key), (int, float)):
            raise ValueError(f"missing numeric field {key}")
    if not 0 <= p["soil_moisture"] <= 100:
        raise ValueError("soil_moisture out of range")
    ctx.store.put_telemetry(did, {k: p[k] for k in ("ts", "soil_moisture", "battery_pct", "flow_lpm")} | {"valve_open": bool(p.get("valve_open", False))})
    return {"stored": True}
