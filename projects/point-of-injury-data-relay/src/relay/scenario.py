"""The guided convoy scenario: three casualties, one link outage, optional in-flight faults."""
from __future__ import annotations

import copy
import math

from . import detect
from .audit import AuditLog
from .edge import run_link
from .hub import Hub
from .sim import trajectory

SECONDS = 1800
CASUALTIES = {
    "ALPHA-1": {"kind": "hemorrhage", "seed": 11, "onset": 600, "slope": 1.0, "device": "dev-a1"},
    "ALPHA-2": {"kind": "stable", "seed": 7, "onset": None, "slope": 1.0, "device": "dev-a2"},
    "ALPHA-3": {"kind": "compensated", "seed": 5, "onset": 450, "slope": 1.0, "device": "dev-a3"},
}
DEFAULT_OUTAGE = (480, 1260)


FAULTS = ("none", "tamper", "lose", "resend")


def run(outage: tuple[int, int] | None = DEFAULT_OUTAGE, fault: str = "none") -> dict:
    if fault not in FAULTS:
        raise ValueError(fault)
    hub = Hub()
    log = AuditLog()
    result = {}
    for name, c in CASUALTIES.items():
        readings, onset = trajectory(c["seed"], c["kind"], SECONDS, c["onset"], c["slope"])
        edge, deliveries = run_link(c["device"], readings, outage)
        if name == "ALPHA-1" and fault == "tamper":
            target = next(r for _, batch in deliveries for r in batch if r["ts"] == 900)
            target["v"]["spo2"] = min(100, target["v"]["spo2"] + 9)
        elif name == "ALPHA-1" and fault == "lose":
            deliveries = [(at, [r for r in batch if not 66 <= r["seq"] <= 69]) for at, batch in deliveries]
        elif name == "ALPHA-1" and fault == "resend":
            deliveries = deliveries + [deliveries[-1]]
        for at, batch in deliveries:
            hub.ingest(at, copy.deepcopy(batch))
        accepted = hub.accepted(c["device"])
        accepted_readings = [{"ts": r["ts"], **r["v"]} for r in accepted]
        edge_alerts = detect.alerts(readings)
        hub_alerts = []
        for a in detect.alerts(accepted_readings) if accepted_readings else []:
            seq = next(r["seq"] for r in accepted if r["ts"] == a["ts"])
            hub_alerts.append({**a, "known_at": hub.arrival[c["device"]][seq]})
        log.append("hub", "ingest", f"{c['device']}:{len(accepted)}")
        result[name] = {
            "device": c["device"], "kind_hidden_from_ui": c["kind"], "onset": onset,
            "series": [[r["ts"], r["hr"], r["sbp"], r["spo2"], 1 if (r["ts"] // 15) in hub.bad_sig.get(c["device"], ()) else 0] for r in readings],
            "peak_queue": edge.peak_queue,
            "edge_alerts": edge_alerts, "hub_alerts": hub_alerts,
            "sync": hub.report(c["device"], expected=len(readings)),
            "records": accepted,
        }
    return {"outage": list(outage) if outage else None, "fault": fault,
            "seconds": SECONDS, "casualties": result, "audit": log}


def lag_minutes(entry: dict) -> float | None:
    if not entry["edge_alerts"] or not entry["hub_alerts"]:
        return None
    a, h = entry["edge_alerts"][0], entry["hub_alerts"][0]
    return round(math.fsum([h["known_at"] - a["ts"]]) / 60, 1)
