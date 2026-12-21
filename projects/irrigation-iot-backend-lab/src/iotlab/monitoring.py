"""CloudWatch-style alarms over the telemetry table. Thresholds mirror terraform/alarms.tf; a test keeps them equal."""
from __future__ import annotations

from .store import Store

ALARMS = {
    "device-offline": {"metric": "seconds_since_last_telemetry", "op": ">", "threshold": 900, "severity": "page"},
    "battery-low": {"metric": "battery_pct", "op": "<", "threshold": 20, "severity": "ticket"},
    "valve-stuck-open": {"metric": "flow_lpm_with_valve_closed", "op": ">", "threshold": 1.0, "severity": "page"},
    "dry-soil-after-run": {"metric": "soil_moisture", "op": "<", "threshold": 15, "severity": "ticket"},
}


def evaluate(store: Store, now: float, dead_letters: int = 0) -> list[dict]:
    fired = []
    for did in store.devices:
        rows = store.telemetry[did]
        if not rows:
            fired.append({"alarm": "device-offline", "device": did, "value": None, "severity": "page"})
            continue
        last = rows[-1]
        age = now - last["ts"]
        checks = {
            "device-offline": age,
            "battery-low": last["battery_pct"],
            "valve-stuck-open": last["flow_lpm"] if not last["valve_open"] else 0.0,
            "dry-soil-after-run": last["soil_moisture"],
        }
        for name, value in checks.items():
            a = ALARMS[name]
            if (value > a["threshold"]) if a["op"] == ">" else (value < a["threshold"]):
                fired.append({"alarm": name, "device": did, "value": round(value, 2), "severity": a["severity"]})
    if dead_letters:
        fired.append({"alarm": "rule-dead-letters", "device": None, "value": dead_letters, "severity": "page"})
    return fired
