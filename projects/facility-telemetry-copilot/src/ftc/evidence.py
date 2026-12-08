"""Every evidence id the agent cites resolves here to the underlying series slice, event or manual section."""
from __future__ import annotations

from . import detect
from .generate import hhmm
from .manuals import BY_ID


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
                "baseline": detect.baseline(spec["series"])[0]}
    if kind == "ev":
        for e in inc["events"]:
            if str(e["n"]) == rest:
                return {"id": eid, "type": "event", **e}
        raise KeyError(eid)
    if kind == "man":
        s = BY_ID[rest]
        return {"id": eid, "type": "manual", "doc": s["doc"], "sec": s["sec"], "title": s["title"], "text": s["text"],
                "actions": s["actions"]}
    raise KeyError(eid)
