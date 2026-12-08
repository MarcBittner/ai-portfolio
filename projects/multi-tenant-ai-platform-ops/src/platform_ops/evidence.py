"""Resolve an evidence id from an investigation back to the telemetry row it names."""

from __future__ import annotations

from . import runbooks
from .telemetry import Incident


def resolve(inc: Incident, eid: str) -> dict | None:
    if eid.startswith("m:"):
        name = eid[2:]
        s = inc.metrics.get(name)
        return {"id": eid, "kind": "metric", "name": name, "onset": inc.onset, "series": s} if s else None
    if eid.startswith("rb:"):
        doc, _, sec = eid[3:].partition("#")
        text = runbooks.get(doc, sec)
        return {"id": eid, "kind": "runbook", "doc": doc, "section": sec, "text": text} if text else None
    pools = {"l": ("log", inc.logs), "t": ("trace", inc.traces), "d": ("deploy", inc.deploys),
             "a": ("annotation", inc.annotations), "x": ("drift", inc.drift)}
    kind, rows = pools.get(eid[:1], (None, []))
    for r in rows:
        if r["id"] == eid:
            return {"id": eid, "kind": kind, **r}
    return None
