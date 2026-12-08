"""Every evidence id the agent cites resolves here to a series slice, an event, a runbook section, a NetBox
discrepancy or the impact calculation."""
from __future__ import annotations

from . import detect, impact
from .generate import hhmm
from .runbook import BY_ID


def resolve(inc: dict, eid: str) -> dict:
    kind, _, rest = eid.partition(":")
    if kind == "ts":
        tag, _, rng = rest.rpartition(":")
        a, _, b = rng.partition("-")
        spec = inc["tags"][tag]
        a, b = max(0, int(a)), min(inc["n"] - 1, int(b))
        if a > b:
            raise KeyError(eid)
        return {"id": eid, "type": "series", "tag": tag, "desc": spec["desc"], "unit": spec["unit"],
                "lo": spec["lo"], "hi": spec["hi"], "limit_ref": spec["limit_ref"], "from": a, "to": b,
                "times": [hhmm(i) for i in range(a, b + 1)], "values": spec["series"][a:b + 1],
                "baseline": round(detect.baseline(spec["series"])[0], 3)}
    if kind == "ev":
        for e in inc["events"]:
            if str(e["n"]) == rest:
                return {"id": eid, "type": "event", **e}
        raise KeyError(eid)
    if kind == "rb":
        s = BY_ID[rest]
        return {"id": eid, "type": "runbook", "doc": s["doc"], "sec": s["sec"], "title": s["title"], "text": s["text"],
                "actions": s["actions"]}
    if kind == "topo":
        for d in inc["topology"]["diff"]:
            if d["id"] == eid:
                return {**d, "type": "topology", "kind": d["type"]}
        raise KeyError(eid)
    if kind == "imp" and rest == "job":
        est = impact.estimate(inc["tags"], inc["job"], inc["n"])
        return {"id": eid, "type": "impact", **{k: v for k, v in est.items() if k != "per_min"},
                "slowdown_by_minute": {hhmm(i): p for i, p in enumerate(est["per_min"]) if p >= 0.02}}
    raise KeyError(eid)
