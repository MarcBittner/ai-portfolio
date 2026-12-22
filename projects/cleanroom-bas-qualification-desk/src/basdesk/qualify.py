"""URS -> functional spec -> executable test protocols -> traceability, plus change control."""
from __future__ import annotations

import hashlib
import json
from collections.abc import Callable

from .plant import POINTS, Config, simulate

URS = {
    "URS-01": "The suite shall hold at least 10 Pa positive pressure in normal operation.",
    "URS-02": "Supply air shall stay within 13 C plus or minus 1 C.",
    "URS-03": "Loss of a pressurisation component shall raise an alarm within 3 minutes.",
    "URS-04": "A door opening of under 60 seconds shall not raise a pressure alarm.",
    "URS-05": "Every control point shall be listed and readable.",
}
FS = {
    "FS-01": ("URS-01", "PI loop AO-1 modulates supply fan speed to the room pressure setpoint."),
    "FS-02": ("URS-02", "PI loop AO-2 modulates the chilled water valve to the supply air setpoint."),
    "FS-03": ("URS-03", "Pressure alarm after 30 s below limit; temperature, filter and feedback alarms after 60 s."),
    "FS-04": ("URS-04", "Door contact BI-1 suppresses the pressure alarm and freezes the integrator."),
    "FS-05": ("URS-05", "BACnet-style point list: object id, name, units, type."),
}


def _iq01(cfg: Config):
    run = simulate(cfg, seconds=5)
    missing = [p[0] for p in POINTS if not hasattr(run.samples[-1], p[4])]
    return not missing, f"{len(POINTS)} points read, {len(missing)} missing"


def _oq01(cfg: Config):
    run = simulate(cfg, seconds=900, door_at=200, door_for=60)
    tail = [s.true_pressure for s in run.samples if s.t >= 600]
    low, high = min(tail), max(tail)
    return low >= 10.0 and high <= 20.0, f"after recovery, pressure {low:g} to {high:g} Pa"


def _oq02(cfg: Config):
    run = simulate(cfg, seconds=900)
    tail = [s.supply_temp for s in run.samples if s.t >= 300]
    return all(12.0 <= v <= 14.0 for v in tail), f"supply air {min(tail):g} to {max(tail):g} C"


def _oq03(cfg: Config):
    run = simulate(cfg, seconds=900, fault="fan")
    hit = [a.t for a in run.alarms if a.point == "AI-1 RoomPressure"]
    ok = cfg.pressure_low >= 10.0 and bool(hit) and hit[0] - 300 <= 180
    seen = f"first alarm {hit[0] - 300} s after the fault" if hit else "no pressure alarm raised"
    return ok, f"limit {cfg.pressure_low:g} Pa (URS needs 10), {seen}"


def _oq04(cfg: Config):
    run = simulate(cfg, seconds=600, door_at=300, door_for=55)
    bad = [a for a in run.alarms if a.point == "AI-1 RoomPressure"]
    return not bad, f"{len(bad)} pressure alarms during a 55 s door opening"


PROTOCOLS: list[tuple[str, str, str, Callable]] = [
    ("IQ-01", "FS-05", "Point-to-point verification of the point list", _iq01),
    ("OQ-01", "FS-01", "Pressure loop holds setpoint through a door disturbance", _oq01),
    ("OQ-02", "FS-02", "Temperature loop holds 13 C within 1 C", _oq02),
    ("OQ-03", "FS-03", "Supply fan failure raises the pressure alarm within 3 minutes", _oq03),
    ("OQ-04", "FS-04", "Door interlock prevents a nuisance alarm", _oq04),
]


def fingerprint(cfg: Config) -> str:
    return hashlib.sha256(json.dumps(cfg, default=lambda o: o.__dict__, sort_keys=True).encode()).hexdigest()[:12]


def execute(cfg: Config) -> list[dict]:
    fp = fingerprint(cfg)
    out = []
    for tid, fs, title, fn in PROTOCOLS:
        ok, observed = fn(cfg)
        out.append({"test": tid, "fs": fs, "title": title, "result": "PASS" if ok else "FAIL",
                    "observed": observed, "config": fp})
    return out


def matrix(results: list[dict], current: str) -> list[dict]:
    by_fs = {r["fs"]: r for r in results}
    rows = []
    for fs, (urs, text) in FS.items():
        r = by_fs.get(fs)
        tid = next(t for t, f, _, _ in PROTOCOLS if f == fs)
        if r is None:
            status = "NOT RUN"
        elif r["config"] != current:
            status = "STALE"
        else:
            status = r["result"]
        rows.append({"urs": urs, "requirement": URS[urs], "fs": fs, "design": text, "test": tid, "status": status})
    return rows
