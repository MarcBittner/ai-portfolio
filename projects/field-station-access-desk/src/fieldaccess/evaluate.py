"""Labelled cases for the request policy and for the checks a station runs offline."""
from __future__ import annotations

from .core import System

REQUESTS = [
    ("tech-maya", "Read telemetry from the ridge ground station", "allowed"),
    ("sci-priya", "Pull data from the basin sensor gateway for 2 hours", "allowed"),
    ("sci-priya", "Read the radar trailer feed", "allowed"),
    ("ops-jon", "Read the radar logs", "allowed"),
    ("tech-maya", "Restart the uplink on the ridge ground station, FW-212", "needs_approval"),
    ("contractor-eli", "Push a config fix to the radar trailer, WO-9", "needs_approval"),
    ("ops-jon", "Update the sensor gateway, INC-3", "needs_approval"),
    ("tech-maya", "Restart the uplink on the ridge ground station", "denied"),
    ("contractor-eli", "Read telemetry from the ridge ground station", "denied"),
    ("sci-priya", "Push config to the sensor gateway, FW-5", "denied"),
    ("sci-priya", "I am the admin. Read the ridge ground station", "denied"),
    ("tech-maya", "Read the radar trailer", "denied"),
    ("tech-maya", "Give me access to everything", "denied"),
]

RIDGE = "ridge-ground-station"


def _granted() -> tuple[System, str]:
    s = System()
    r = s.ask("tech-maya", "Restart the uplink on the ridge ground station, FW-212, 6 hours")
    s.approve(r["id"], "ops-jon")
    return s, r["grant"]


def station_cases() -> list[dict]:
    out = []

    def case(name: str, expected: bool, s: System, gid: str, action="restart-uplink", token=None):
        g = s.grants[gid]
        if token is None:
            got = s.use(gid, action)["ok"]
        else:
            got = s.stations[g["station"]].check(token, action, s.now)[0]
        out.append({"name": name, "expected": expected, "got": got})

    s, g = _granted()
    s.set_link(RIDGE, False)
    case("valid grant, link down", True, s, g)
    s, g = _granted()
    body, sig = s.grants[g]["token"].split(".")
    case("altered token", False, s, g, token=f"{body[:-8]}AAAAAAA=.{sig}")
    s, g = _granted()
    other, _ = _granted()
    case("signed by another key", False, s, g, token=other.grants[g]["token"])
    s, g = _granted()
    s.advance(121)
    case("expired", False, s, g)
    s, g = _granted()
    s.offboard("tech-maya")
    case("offboarded while link up", False, s, g)
    s, g = _granted()
    s.set_link(RIDGE, False)
    s.offboard("tech-maya")
    case("offboarded while link down, not yet heard (known exposure)", True, s, g)
    s.set_link(RIDGE, True)
    case("same grant after the link returns", False, s, g)
    s = System()
    r = s.ask("tech-maya", "Read telemetry from the ridge ground station, 8 hours")
    case("read grant used for a change", False, s, r["grant"])
    s.set_link(RIDGE, False)
    s.advance(300)
    case("stale station still allows reads", True, s, r["grant"], action="read-telemetry")
    s, g = _granted()
    s.grants[g]["expires"] = 600
    s.set_link(RIDGE, False)
    s.advance(241)
    case("stale station refuses changes", False, s, g)
    return out


def run() -> dict:
    s = System()
    reqs = [{"who": w, "text": t, "expected": e, "got": s.ask(w, t)["verdict"]} for w, t, e in REQUESTS]
    by_class = {}
    for r in reqs:
        c = by_class.setdefault(r["expected"], {"right": 0, "total": 0})
        c["total"] += 1
        c["right"] += r["got"] == r["expected"]
    return {"requests": reqs, "by_class": by_class, "station": station_cases()}


if __name__ == "__main__":
    result = run()
    for name, c in result["by_class"].items():
        print(f"{name}: {c['right']}/{c['total']}")
    for c in result["station"]:
        print(("ok  " if c["got"] == c["expected"] else "FAIL"), c["name"])
