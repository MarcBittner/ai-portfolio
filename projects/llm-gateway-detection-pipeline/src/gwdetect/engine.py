"""Detections as code: rules are data (rules.json, versioned), this module runs them over events in ingest order."""

import json
from collections import defaultdict, deque
from functools import lru_cache
from pathlib import Path

RULES_FILE = Path(__file__).parent / "rules.json"
SEVERITIES = ["low", "medium", "high", "critical"]


@lru_cache(maxsize=1)
def rules() -> list[dict]:
    return json.loads(RULES_FILE.read_text())


def rule(rid: str) -> dict:
    return next(r for r in rules() if r["id"] == rid)


def version(r: dict, v: int | None = None) -> dict:
    vs = r["versions"]
    return next((x for x in vs if x["v"] == v), vs[-1]) if v else vs[-1]


def _cond(e: dict, c: list) -> bool:
    field, op, arg = c[0], c[1], (c[2] if len(c) > 2 else None)
    x = e.get(field)
    if op == "absent":
        return x is None
    if op == "present":
        return x is not None
    if x is None:
        return False
    return {"eq": lambda: x == arg, "ne": lambda: x != arg, "in": lambda: x in arg, "gte": lambda: x >= arg,
            "lt": lambda: x < arg, "gt": lambda: x > arg, "contains": lambda: arg in str(x)}[op]()


def matches(e: dict, spec: dict, r: dict) -> bool:
    return e["src"] in r["src"] and all(_cond(e, c) for c in spec["where"]) and not any(_cond(e, c) for c in spec["exclude"])


def _value(win: deque, spec: dict) -> float:
    if spec["agg"] == "count":
        return len(win)
    vals = [e[spec["field"]] for e in win if spec["field"] in e]
    return len(set(vals)) if spec["agg"] == "distinct" else round(sum(vals), 2)


def run(rid: str, events: list[dict], v: int | None = None) -> list[dict]:
    r = rule(rid)
    spec = version(r, v)
    groups: dict[str, list[dict]] = defaultdict(list)
    for e in sorted(events, key=lambda e: (e["ing"], e["id"])):
        if matches(e, spec, r):
            groups[str(e.get(spec["group_by"], "-"))].append(e)
    out = []
    for g, evs in groups.items():
        win: deque = deque()
        muted = -1
        for e in evs:
            win.append(e)
            while win and win[0]["t"] < e["t"] - spec["window"]:
                win.popleft()
            val = _value(win, spec)
            if val >= spec["threshold"] and e["ing"] > muted:
                out.append({"id": f"{rid}.v{spec['v']}.{g}.{e['ing']}", "rule": rid, "version": spec["v"], "name": r["name"], "severity": r["severity"],
                            "group": g, "t": e["ing"], "value": val, "evidence": [x["id"] for x in win], "first_t": win[0]["t"]})
                muted = e["ing"] + spec["window"]
    return sorted(out, key=lambda a: a["t"])


def run_all(events: list[dict], v: int | None = None) -> list[dict]:
    return sorted((a for r in rules() for a in run(r["id"], events, v)), key=lambda a: (a["t"], a["rule"]))
