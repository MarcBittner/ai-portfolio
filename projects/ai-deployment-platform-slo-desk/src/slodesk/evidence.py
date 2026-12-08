"""Resolve evidence ids (ts:<tag>:<a>-<b>, ev:<n>, rb:<section>) to the data they cite."""
from __future__ import annotations

from .generate import hhmm
from .runbooks import BY_ID


def resolve(inc: dict, eid: str) -> dict:
    kind, _, rest = eid.partition(":")
    if kind == "ts":
        tag, _, rng = rest.rpartition(":")
        a, _, b = rng.partition("-")
        t = inc["tags"][tag]
        lo, hi = max(0, int(a)), min(inc["n"] - 1, int(b))
        if lo > hi:
            raise ValueError(eid)
        return {"id": eid, "type": "metric", "tag": tag, "unit": t["unit"], "desc": t["desc"], "from": hhmm(lo), "to": hhmm(hi),
                "t0": lo, "values": t["series"][lo: hi + 1], "limit_hi": t["hi"], "limit_lo": t["lo"]}
    if kind == "ev":
        e = next(x for x in inc["events"] if x["n"] == int(rest))
        return {"id": eid, "type": "event", **e}
    if kind == "rb":
        s = BY_ID[rest]
        return {"id": eid, "type": "runbook", "title": s["title"], "text": s["text"]}
    raise KeyError(eid)
