"""Device library: what each known model exposes, with plausible physical ranges."""

from __future__ import annotations

from typing import Any

MODELS: dict[str, dict[str, Any]] = {
    "CRAC-X200": {
        "kind": "cooling",
        "protocol": "bacnet",
        "transport": "udp",
        "port": 47808,
        "points": [
            {
                "name": "supply_air_temp",
                "address": "analog-input,1",
                "scale": 1.0,
                "unit": "C",
                "lo": 10,
                "hi": 30,
            },
            {
                "name": "return_air_temp",
                "address": "analog-input,2",
                "scale": 1.0,
                "unit": "C",
                "lo": 15,
                "hi": 40,
            },
            {
                "name": "fan_speed",
                "address": "analog-input,3",
                "scale": 1.0,
                "unit": "%",
                "lo": 0,
                "hi": 100,
            },
        ],
    },
    "PDU-M48": {
        "kind": "power",
        "protocol": "modbus",
        "transport": "tcp",
        "port": 502,
        "points": [
            {
                "name": "current",
                "address": "holding,100",
                "scale": 0.1,
                "unit": "A",
                "lo": 0,
                "hi": 64,
            },
            {
                "name": "voltage",
                "address": "holding,101",
                "scale": 0.1,
                "unit": "V",
                "lo": 180,
                "hi": 260,
            },
            {
                "name": "power",
                "address": "holding,102",
                "scale": 0.01,
                "unit": "kW",
                "lo": 0,
                "hi": 15,
            },
        ],
    },
    "TH-100": {
        "kind": "environment",
        "protocol": "modbus",
        "transport": "tcp",
        "port": 502,
        "points": [
            {
                "name": "temperature",
                "address": "input,30001",
                "scale": 0.1,
                "unit": "C",
                "lo": 0,
                "hi": 60,
            },
            {
                "name": "humidity",
                "address": "input,30002",
                "scale": 0.1,
                "unit": "%",
                "lo": 0,
                "hi": 100,
            },
        ],
    },
    "UPS-S10": {
        "kind": "power",
        "protocol": "snmp",
        "transport": "udp",
        "port": 161,
        "points": [
            {
                "name": "battery_temp",
                "address": "1.3.6.1.2.1.33.1.2.7.0",
                "scale": 1.0,
                "unit": "C",
                "lo": 5,
                "hi": 55,
            },
            {
                "name": "output_load",
                "address": "1.3.6.1.2.1.33.1.4.4.1.5.1",
                "scale": 1.0,
                "unit": "%",
                "lo": 0,
                "hi": 100,
            },
            {
                "name": "minutes_remaining",
                "address": "1.3.6.1.2.1.33.1.2.3.0",
                "scale": 1.0,
                "unit": "min",
                "lo": 0,
                "hi": 600,
            },
        ],
    },
}

PLAUSIBLE: dict[str, tuple[float, float]] = {
    "chw_supply": (2, 20),
    "chw_return": (5, 30),
    "flow": (0, 200),
    "temp": (-10, 120),
    "pressure": (0, 1000),
    "current": (0, 400),
    "default": (0, 1000),
}

SCALES = (1000.0, 100.0, 10.0, 1.0, 0.1, 0.01, 0.001)
UNITS = {"C", "A", "V", "kW", "%", "min", "L/s", "kPa", "Hz"}


def plausible_range(point_name: str) -> tuple[float, float]:
    for key, rng in PLAUSIBLE.items():
        if key != "default" and key in point_name:
            return rng
    return PLAUSIBLE["default"]
