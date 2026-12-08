"""Rollout tracking across teams from a progress ledger, plus values that came back into the tree after the move."""
from __future__ import annotations

from datetime import date
from typing import Any

from .classify import build_groups
from .data import AS_OF
from .scan import scan_customer

STEPS = ("imported", "rotated", "verified")
STALL_DAYS = 7


def _age(d: str) -> int:
    return (date.fromisoformat(AS_OF) - date.fromisoformat(d)).days


def rollout(c: dict[str, Any]) -> dict[str, Any]:
    groups = build_groups(c)
    paths = {g["path"] for g in groups}
    ledger = c["progress"]
    unknown = sorted({e["path"] for e in ledger if e["path"] not in paths})
    teams: dict[str, dict[str, Any]] = {}
    for g in groups:
        t = teams.setdefault(g["team"], {"team": g["team"], "secrets": 0, "imported": 0, "rotated": 0, "verified": 0,
                                         "rotation_owed": 0, "last": ""})
        t["secrets"] += 1
        t["rotation_owed"] += g["rotation"] == "required"
        done = {e["step"] for e in ledger if e["path"] == g["path"]}
        for s in STEPS:
            t[s] += s in done
        last = max((e["date"] for e in ledger if e["path"] == g["path"]), default="")
        t["last"] = max(t["last"], last)
    rows = []
    for t in sorted(teams.values(), key=lambda x: x["team"]):
        started = t["imported"] > 0
        if t["verified"] == t["secrets"]:
            state = "done"
        elif not started:
            state = "not started"
        elif _age(t["last"]) >= STALL_DAYS:
            state = "stalled"
        else:
            state = "in progress"
        rows.append({**t, "state": state, "idle_days": _age(t["last"]) if t["last"] else None,
                     "pct": round(100 * t["verified"] / t["secrets"]) if t["secrets"] else 0})
    regress = []
    for h in c["history"]:
        if h["action"] != "add":
            continue
        for f in scan_customer({**c, "history": [h]})["history"]:
            imported = [e for g in groups if f.fp in {x["fp"] for x in g["envs"].values()} for e in ledger
                        if e["path"] == g["path"] and e["step"] == "imported" and e["date"] < h["date"]]
            if imported:
                regress.append({"commit": h["sha"], "date": h["date"], "file": h["path"], "line": f.line, "key": f.key,
                                "masked": f.masked, "fp": f.fp, "imported_on": imported[0]["date"],
                                "detail": "a value that was already imported was committed again"})
    total = sum(r["secrets"] for r in rows)
    return {"as_of": AS_OF, "teams": rows, "regressions": regress, "unknown_ledger_paths": unknown,
            "verified_pct": round(100 * sum(r["verified"] for r in rows) / total) if total else 0}
