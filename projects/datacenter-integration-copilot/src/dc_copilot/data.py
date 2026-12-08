"""Three synthetic customer sites (all names, addresses and readings are fictional)."""

from __future__ import annotations

import random
from copy import deepcopy
from typing import Any

from .catalog import MODELS

SAMPLES_PER_POINT = 6


def _samples(device: dict[str, Any], seed: int) -> list[dict[str, Any]]:
    rng = random.Random(seed)
    base = {
        "supply_air_temp": 18.2,
        "return_air_temp": 27.4,
        "fan_speed": 62,
        "current": 21.4,
        "voltage": 230.1,
        "power": 4.62,
        "temperature": 24.3,
        "humidity": 45.0,
        "battery_temp": 27,
        "output_load": 38,
        "minutes_remaining": 41,
    }
    out = []
    points = (
        MODELS[device["model"]]["points"] if device["model"] in MODELS else device["sample_points"]
    )
    for p in points:
        for i in range(SAMPLES_PER_POINT):
            value = p["base"] if "base" in p else base[p["name"]]
            value *= 1 + rng.uniform(-0.02, 0.02)
            raw = round(value / p["scale"]) if p.get("scale") else round(value / p["raw_scale"])
            out.append({"device": device["id"], "point": p["name"], "raw": raw, "t": i * 30})
    return out


def _dev(id, model, host, vlan, **kw):
    return {"id": id, "model": model, "host": host, "vlan": vlan, **kw}


def _logs_ok(dev: dict[str, Any], collector: str, ip: str) -> list[str]:
    m = MODELS.get(
        dev["model"],
        {
            "protocol": dev.get("protocol", "modbus"),
            "port": dev.get("port", 502),
            "transport": "tcp",
        },
    )
    p, port = m["protocol"], m["port"]
    if p == "modbus":
        return [
            f"0.000 TCP {collector}:49822 > {ip}:{port} SYN",
            f"0.001 TCP {ip}:{port} > {collector}:49822 SYN-ACK",
            "0.002 MODBUS req unit=1 fc=03 addr=100 count=3",
            "0.004 MODBUS resp unit=1 fc=03 ok bytes=6",
        ]
    if p == "snmp":
        return [
            f"0.000 UDP {collector}:50211 > {ip}:161 SNMP get-request community=ops-ro",
            f"0.003 UDP {ip}:161 > {collector}:50211 SNMP get-response ok varbinds=3",
        ]
    return [
        f"0.000 UDP {collector}:47808 > {ip}:47808 BACNET ReadProperty analog-input,1",
        f"0.002 UDP {ip}:47808 > {collector}:47808 BACNET ComplexAck ok",
    ]


def _build() -> dict[str, dict[str, Any]]:
    harbor = {
        "id": "harbor",
        "name": "Harbor Colo (clean)",
        "site": "Wholesale colocation hall, 2 MW, 2 CRACs, 2 PDUs, 1 UPS",
        "notes": [
            {
                "id": "N1",
                "text": "Collector VM sits on VLAN 20. Facilities wants supply air temp and PDU load on one dashboard.",
            },
            {
                "id": "N2",
                "text": "UPS is addressed by hostname ups-a.harbor.local; the DNS server is 10.20.0.2.",
            },
            {"id": "N3", "text": "Maintenance window is Tuesday 02:00-04:00 only."},
            {"id": "N4", "text": "Operations asked for an alert when PDU load passes 80 percent."},
        ],
        "collector": {"ip": "10.20.0.5", "vlan": 20},
        "vlans": {20: "10.20.0.0/24", 30: "10.30.4.0/24", 40: "10.40.1.0/24", 50: "10.50.2.0/24"},
        "dns": {
            "resolver": "10.20.0.2",
            "resolver_vlan": 20,
            "records": {"ups-a.harbor.local": "10.50.2.9"},
        },
        "firewall": [
            {"id": "FW-1", "src": 20, "dst": 30, "proto": "tcp", "port": 502, "action": "allow"},
            {"id": "FW-2", "src": 20, "dst": 40, "proto": "udp", "port": 47808, "action": "allow"},
            {"id": "FW-3", "src": 20, "dst": 50, "proto": "udp", "port": 161, "action": "allow"},
        ],
        "devices": [
            _dev("crac-1", "CRAC-X200", "10.40.1.11", 40),
            _dev("crac-2", "CRAC-X200", "10.40.1.12", 40),
            _dev("pdu-a1", "PDU-M48", "10.30.4.21", 30),
            _dev("pdu-a2", "PDU-M48", "10.30.4.22", 30),
            _dev("ups-a", "UPS-S10", "ups-a.harbor.local", 50, community="ops-ro"),
        ],
    }
    north = {
        "id": "northfield",
        "name": "Northfield DC (broken integration)",
        "site": "Enterprise data hall, 4 PDUs, 2 humidity sensors, 1 CRAC; PDUs and sensors are not reporting",
        "notes": [
            {
                "id": "N1",
                "text": "Collector is on VLAN 20. PDUs and temperature sensors are on VLAN 30. The CRAC is on VLAN 40.",
            },
            {
                "id": "N2",
                "text": "Change freeze until January 8. The network team owns the firewall and needs five days for any change.",
            },
            {
                "id": "N3",
                "text": "The previous vendor's tool showed the PDUs fine from a laptop plugged into VLAN 30.",
            },
            {
                "id": "N4",
                "text": "Customer wants per-rack power on the dashboard before the audit.",
            },
        ],
        "collector": {"ip": "10.20.0.5", "vlan": 20},
        "vlans": {20: "10.20.0.0/24", 30: "10.30.4.0/24", 40: "10.40.1.0/24"},
        "dns": {"resolver": "10.20.0.2", "resolver_vlan": 20, "records": {}},
        "firewall": [
            {"id": "FW-1", "src": 20, "dst": 30, "proto": "tcp", "port": 22, "action": "allow"},
            {"id": "FW-2", "src": 20, "dst": 40, "proto": "udp", "port": 47808, "action": "allow"},
        ],
        "devices": [
            _dev("crac-1", "CRAC-X200", "10.40.1.11", 40),
            _dev("pdu-n1", "PDU-M48", "10.30.4.31", 30),
            _dev("pdu-n2", "PDU-M48", "10.30.4.32", 30),
            _dev("pdu-n3", "PDU-M48", "10.30.4.33", 30),
            _dev("th-n1", "TH-100", "10.30.4.41", 30),
        ],
    }
    lake = {
        "id": "lakeside",
        "name": "Lakeside Edge (new chiller model)",
        "site": "Edge site with a chiller model that is not in the device library yet",
        "notes": [
            {
                "id": "N1",
                "text": "Chiller controller is a CHILLER-Q9 on VLAN 30, Modbus TCP. Vendor sheet gives units but register scaling is missing.",
            },
            {
                "id": "N2",
                "text": "Legacy BMS vendor will not share documentation. Single DNS resolver, 10.20.0.2.",
            },
            {"id": "N3", "text": "No downtime allowed on the chiller; read-only access only."},
        ],
        "collector": {"ip": "10.20.0.5", "vlan": 20},
        "vlans": {20: "10.20.0.0/24", 30: "10.30.4.0/24", 50: "10.50.2.0/24"},
        "dns": {
            "resolver": "10.20.0.2",
            "resolver_vlan": 20,
            "records": {"ups-l.lakeside.local": "10.50.2.9"},
        },
        "firewall": [
            {"id": "FW-1", "src": 20, "dst": 30, "proto": "tcp", "port": 502, "action": "allow"},
            {"id": "FW-2", "src": 20, "dst": 50, "proto": "udp", "port": 161, "action": "allow"},
        ],
        "devices": [
            _dev(
                "chiller-1",
                "CHILLER-Q9",
                "10.30.4.60",
                30,
                protocol="modbus",
                transport="tcp",
                port=502,
                sample_points=[
                    {
                        "name": "chw_supply_temp",
                        "address": "holding,40010",
                        "unit": "C",
                        "raw_scale": 0.01,
                        "scale": None,
                        "base": 7.2,
                    },
                    {
                        "name": "chw_return_temp",
                        "address": "holding,40011",
                        "unit": "C",
                        "raw_scale": 0.01,
                        "scale": None,
                        "base": 12.4,
                    },
                    {
                        "name": "flow_rate",
                        "address": "holding,40012",
                        "unit": "L/s",
                        "raw_scale": 0.01,
                        "scale": None,
                        "base": 38.5,
                    },
                ],
            ),
            _dev("ups-l", "UPS-S10", "ups-l.lakeside.local", 50, community="ops-ro"),
            _dev("pdu-l1", "PDU-M48", "10.30.4.62", 30),
        ],
    }
    return {c["id"]: c for c in (harbor, north, lake)}


def _finish(customers: dict[str, dict[str, Any]]) -> None:
    for ci, c in enumerate(customers.values()):
        c["samples"] = []
        c["logs"] = {}
        for di, d in enumerate(c["devices"]):
            c["samples"] += _samples(d, 1000 * ci + di)
            ip = c["dns"]["records"].get(d["host"], d["host"])
            c["logs"][d["id"]] = _logs_ok(d, c["collector"]["ip"], ip)
    n = customers["northfield"]
    col = n["collector"]["ip"]
    for did in ("pdu-n1", "pdu-n2", "pdu-n3", "th-n1"):
        ip = next(d["host"] for d in n["devices"] if d["id"] == did)
        n["logs"][did] = [
            f"0.000 TCP {col}:49822 > {ip}:502 SYN",
            f"0.000 FW drop rule=default-deny {col} > {ip}:502/tcp",
            f"1.000 TCP {col}:49822 > {ip}:502 SYN retransmit",
            f"1.000 FW drop rule=default-deny {col} > {ip}:502/tcp",
            f"3.000 TCP {col}:49822 > {ip}:502 SYN retransmit",
            "7.000 collector poll timeout after 3 attempts",
        ]


CUSTOMERS = _build()
_finish(CUSTOMERS)


def get_customer(cid: str) -> dict[str, Any]:
    if cid not in CUSTOMERS:
        raise KeyError(cid)
    return deepcopy(CUSTOMERS[cid])


def customer_summary(c: dict[str, Any]) -> dict[str, Any]:
    return {"id": c["id"], "name": c["name"], "site": c["site"], "devices": len(c["devices"])}
