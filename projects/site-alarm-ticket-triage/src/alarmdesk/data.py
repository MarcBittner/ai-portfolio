"""Synthetic sites, topology and alarm feeds. Fictional; t is seconds from 02:00:00 UTC."""

from __future__ import annotations

import json
import random
from typing import Any

TYPES: dict[str, dict[str, Any]] = {
    "on_battery": {"label": "UPS on battery", "prio": 2},
    "undervoltage": {"label": "PDU undervoltage", "prio": 2},
    "overload": {"label": "PDU overload", "prio": 3},
    "fan_fail": {"label": "cooling fan failure", "prio": 2},
    "temp_high": {"label": "rack inlet temperature high", "prio": 2},
    "stale": {"label": "telemetry stale", "prio": 3},
    "heartbeat_lost": {"label": "gateway heartbeat lost", "prio": 2},
    "link_down": {"label": "switch link down", "prio": 2},
    "door_forced": {"label": "door forced open", "prio": 1},
    "door_open": {"label": "door held open", "prio": 4},
    "badge_offline": {"label": "badge reader offline", "prio": 3},
}
NEVER_SUPPRESS = {"door_forced"}
SLA_MIN = {1: 15, 2: 60, 3: 240, 4: 1440}
QUEUE = {
    "ups": "facilities", "pdu": "facilities", "crac": "facilities", "rack": "facilities",
    "gateway": "network-telemetry", "switch": "network-telemetry", "sensor": "network-telemetry",
    "door": "security", "badge": "security",
}  # fmt: skip

SITES: dict[str, dict[str, Any]] = {
    "iad1": {
        "name": "Ashburn 1",
        "topo": {
            "ups-a": ("ups", None),
            "pdu-a1": ("pdu", "ups-a"),
            "pdu-a2": ("pdu", "ups-a"),
            "rack-r01": ("rack", "pdu-a1"),
            "rack-r02": ("rack", "pdu-a2"),
            "badge-2": ("badge", None),
        },
    },
    "ord1": {
        "name": "Chicago 1",
        "topo": {"gw-1": ("gateway", None)}
        | {f"s{i:02d}": ("sensor", "gw-1") for i in range(1, 9)},
    },
    "dfw1": {
        "name": "Dallas 1",
        "topo": {
            "ups-b": ("ups", None),
            "pdu-b1": ("pdu", "ups-b"),
            "pdu-b2": ("pdu", "ups-b"),
            "door-3": ("door", None),
        },
    },
    "sea1": {
        "name": "Seattle 1",
        "topo": {
            "crac-2": ("crac", None),
            "rack-r11": ("rack", "crac-2"),
            "rack-r12": ("rack", "crac-2"),
            "rack-r13": ("rack", "crac-2"),
            "ups-c": ("ups", None),
            "pdu-c1": ("pdu", "ups-c"),
        },
    },
    "pdx1": {
        "name": "Portland 1",
        "topo": {
            "door-1": ("door", None),
            "sw-7": ("switch", None),
            "ups-d": ("ups", None),
        },
    },
}
MAINTENANCE = [
    {"site": "dfw1", "equip": "ups-b", "start": 600, "end": 4200, "ref": "CHG-2217 UPS-B battery test"}
]
RUNBOOK: dict[str, list[str]] = {
    "on_battery": ["Confirm utility feed state at the ATS.", "Check UPS runtime remaining.", "If runtime < 10 min start load shed per site plan."],
    "fan_fail": ["Check CRAC alarm panel for the failed fan.", "Move portable cooling to the affected aisle.", "Dispatch the cooling vendor."],
    "heartbeat_lost": ["Ping the gateway management address.", "Check upstream switch port.", "Power-cycle the gateway only after the switch check."],
    "link_down": ["Check port state on the peer switch.", "Swap the patch cable or optic.", "Open a carrier ticket if the uplink is leased."],
    "door_forced": ["Pull camera footage for the door.", "Call the on-site guard.", "Lock down the hall badge access until cleared."],
    "door_open": ["Check whether the door latch is worn.", "Raise a low-priority facilities job."],
    "badge_offline": ["Check reader power and network link.", "Fall back to guard sign-in."],
    "overload": ["Read per-outlet load.", "Move the heaviest outlet to the paired PDU."],
    "undervoltage": ["Read the upstream UPS state first.", "Do not reset breakers."],
    "temp_high": ["Read the aisle sensors.", "Check the cooling unit serving the aisle."],
    "stale": ["Check the gateway these sensors report through."],
}  # fmt: skip


def ancestors(site: str, equip: str) -> list[str]:
    topo = SITES[site]["topo"]
    out: list[str] = []
    cur = topo.get(equip, (None, None))[1]
    while cur:
        out.append(cur)
        cur = topo[cur][1]
    return out


def kind(site: str, equip: str) -> str:
    return SITES[site]["topo"][equip][0]


def _site_alarms(site: str, rng: random.Random, late_child: bool) -> list[tuple]:
    """(t, equip, type, truth) where truth is the root 'equip|type' or 'SUPPRESSED'."""
    j = lambda a, b: rng.randint(a, b)  # noqa: E731
    out: list[tuple] = []
    if site == "iad1":
        r = "ups-a|on_battery"
        out += [(j(0, 10), "ups-a", "on_battery", r), (j(20, 40), "pdu-a1", "undervoltage", r),
                (j(20, 45), "pdu-a2", "undervoltage", r), (j(180, 260), "rack-r01", "temp_high", r),
                (j(60, 90), "rack-r02", "stale", r)]  # fmt: skip
        out += [(j(300, 340) + 20 * i, "badge-2", "badge_offline", "badge-2|badge_offline") for i in range(3)]
    elif site == "ord1":
        r = "gw-1|heartbeat_lost"
        out.append((j(0, 10), "gw-1", "heartbeat_lost", r))
        out += [(j(40, 120), f"s{i:02d}", "stale", r) for i in range(1, 9)]
    elif site == "dfw1":
        s = "SUPPRESSED"
        out += [(j(700, 720), "ups-b", "on_battery", s), (j(725, 745), "pdu-b1", "undervoltage", s),
                (j(725, 745), "pdu-b2", "undervoltage", s), (j(900, 960), "door-3", "door_forced", "door-3|door_forced")]  # fmt: skip
    elif site == "sea1":
        r = "crac-2|fan_fail"
        out += [(j(100, 110), "crac-2", "fan_fail", r), (j(220, 250), "rack-r11", "temp_high", r),
                (j(240, 270), "rack-r12", "temp_high", r), (j(250, 290), "rack-r13", "temp_high", r)]  # fmt: skip
        out.append((j(400, 430), "pdu-c1", "overload", "pdu-c1|overload"))
        if late_child:
            out.append((100 + 900 + j(0, 30), "rack-r13", "temp_high", r))
    elif site == "pdx1":
        out += [(20 * i + j(0, 5), "door-1", "door_open", "door-1|door_open") for i in range(20)]
        out.append((j(300, 310), "sw-7", "link_down", "sw-7|link_down"))
        out.append((j(330, 340), "ups-d", "on_battery", "ups-d|on_battery"))
    return out


def build_feed(seed: int = 0, late_child: bool = False) -> tuple[list[dict], dict[str, str]]:
    """Alarms (without truth) plus alarm_id -> ground-truth root key 'site|equip|type' or SUPPRESSED."""
    rng = random.Random(seed)
    alarms: list[dict] = []
    truth: dict[str, str] = {}
    for site in SITES:
        for t, equip, typ, tr in _site_alarms(site, rng, late_child):
            aid = f"{site}-{len(alarms):03d}"
            alarms.append({"id": aid, "t": t, "site": site, "equip": equip, "type": typ})
            truth[aid] = tr if tr == "SUPPRESSED" else f"{site}|{tr}"
    alarms.sort(key=lambda a: (a["t"], a["id"]))
    return alarms, truth


def build_messages(seed: int = 0) -> list[str]:
    """What the queue delivers: at-least-once duplicates, out-of-order, two malformed bodies."""
    alarms, _ = build_feed(seed)
    rng = random.Random(seed + 1)
    msgs = [json.dumps(a) for a in alarms]
    msgs += [json.dumps(a) for a in rng.sample(alarms, max(2, len(alarms) // 12))]
    msgs.append('{"id": "x-1", "t": 5, "equip": "ups-a", "type": "on_battery"}')
    msgs.append("{not json")
    rng.shuffle(msgs)
    return msgs
