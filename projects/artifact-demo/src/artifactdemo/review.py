"""Checkpoint diffs, the BOM gate and per-session review state."""

from __future__ import annotations

import csv
import io
import itertools
import re
import secrets
import threading
from collections import OrderedDict
from datetime import UTC, datetime

from . import netlist, physics, sample
from .layout import LAYOUT, position_new_part

REVIEWERS = {
    "power": {"name": "Priya Raman", "role": "Power lead"},
    "signal": {"name": "Tomas Weiss", "role": "Signal lead"},
}
KIND_OF_RULE = {rule: kind for rule, _, kind in physics.RULES}
MAX_SESSIONS = 300


def seed_design() -> dict:
    return netlist.parse(sample.netlist())


def design_diff(old: dict, new: dict) -> list[dict]:
    out: list[dict] = []
    for ref in sorted(set(new["parts"]) - set(old["parts"])):
        nets = sorted(n for n, ps in new["nets"].items() if any(p["ref"] == ref for p in ps))
        out.append({"kind": "added", "ref": ref, "detail": f"{new['parts'][ref]['value']} on {' / '.join(nets)}"})
    for ref in sorted(set(old["parts"]) - set(new["parts"])):
        out.append({"kind": "removed", "ref": ref, "detail": old["parts"][ref]["value"]})
    for ref in sorted(set(old["parts"]) & set(new["parts"])):
        a, b = old["parts"][ref], new["parts"][ref]
        if a["value"] != b["value"]:
            out.append({"kind": "changed", "ref": ref, "detail": f"value {a['value']} to {b['value']}"})
        for k in sorted(set(a["fields"]) | set(b["fields"])):
            if a["fields"].get(k) != b["fields"].get(k):
                out.append({"kind": "changed", "ref": ref,
                            "detail": f"{k} {a['fields'].get(k, 'none')} to {b['fields'].get(k, 'none')}"})
    return out


def ghost_of(design: dict, change: dict) -> dict:
    edited = physics.apply_change(design, change)
    diff = design_diff(design, edited)
    positions = {}
    for d in diff:
        if d["kind"] == "added":
            net = change.get("net", "")
            positions[d["ref"]] = position_new_part(edited, d["ref"], net)
    return {"design": edited, "diff": diff, "positions": positions,
            "added": [d["ref"] for d in diff if d["kind"] == "added"],
            "changed": [d["ref"] for d in diff if d["kind"] == "changed"]}


def recheck(design: dict, finding_id: str, change: dict) -> dict:
    before = physics.check(design)
    edited = physics.apply_change(design, change)
    after = physics.check(edited)
    b_ids, a_ids = {f["id"] for f in before}, {f["id"] for f in after}
    rules = []
    for rule, title, _ in physics.RULES:
        nb = sum(f["rule"] == rule for f in before)
        na = sum(f["rule"] == rule for f in after)
        rules.append({"rule": rule, "title": title, "before": nb, "after": na,
                      "status": "pass" if na == 0 else "fail", "changed": nb != na})
    new = sorted(a_ids - b_ids)
    cleared = finding_id not in a_ids
    return {"rules": rules, "target_cleared": cleared, "new_findings": new,
            "remaining": len(after), "passed": cleared and not new}


def _natural(ref: str) -> tuple:
    return tuple(int(t) if t.isdigit() else t for t in re.split(r"(\d+)", ref))


def bom_rows(design: dict) -> list[dict]:
    return [{"ref": ref, "value": p["value"], "footprint": p["footprint"],
             "fields": "; ".join(f"{k}={v}" for k, v in p["fields"].items())}
            for ref, p in sorted(design["parts"].items(), key=lambda kv: _natural(kv[0]))]


def bom_csv(design: dict) -> str:
    out = io.StringIO()
    w = csv.writer(out)
    w.writerow(["ref", "value", "footprint", "fields"])
    for r in bom_rows(design):
        w.writerow([("'" + c if c.startswith(("=", "+", "-", "@")) else c)
                    for c in (r["ref"], r["value"], r["footprint"], r["fields"])])
    return out.getvalue()


class Session:
    def __init__(self) -> None:
        self.design = seed_design()
        self.proposals: dict[str, dict] = {}
        self.ids = itertools.count(1)
        open_now = len(physics.check(self.design))
        self.checkpoints = [{"id": "v1", "name": "Imported board", "reviewer": None, "finding_id": None,
                             "change": None, "diff": [], "at": now_str(), "findings_open": open_now}]

    def refresh_ghosts(self) -> None:
        open_ids = {f["id"] for f in physics.check(self.design)}
        for p in self.proposals.values():
            if p["status"] == "pending" and p["finding_id"] not in open_ids:
                p["status"] = "stale"
            if p["status"] != "pending" or not p["change"]:
                p["ghost"] = None
                continue
            try:
                p["ghost"] = ghost_of(self.design, p["change"])
            except ValueError:
                p["ghost"], p["status"] = None, "stale"

    def view(self) -> dict:
        self.refresh_ghosts()
        findings = physics.check(self.design)
        errors = [f for f in findings if f["severity"] == "error"]
        pending = {p["finding_id"]: p["id"] for p in self.proposals.values() if p["status"] == "pending"}
        return {"design": self.design, "layout": LAYOUT, "findings": findings, "pending": pending,
                "rules": [{"rule": r, "title": t, "kind": k, "reviewer": REVIEWERS[k],
                           "open": sum(f["rule"] == r for f in findings)} for r, t, k in physics.RULES],
                "proposals": list(self.proposals.values()), "checkpoints": self.checkpoints,
                "bom": {"gate": "blocked" if errors else "open", "open_findings": len(errors),
                        "rows": bom_rows(self.design)},
                "reviewers": list(REVIEWERS.values())}


def now_str() -> str:
    return datetime.now(UTC).strftime("%H:%M:%S UTC")


class Sessions:
    def __init__(self) -> None:
        self._by_id: OrderedDict[str, Session] = OrderedDict()
        self._lock = threading.Lock()

    def get(self, sid: str | None) -> tuple[str, Session]:
        with self._lock:
            if sid and sid in self._by_id:
                self._by_id.move_to_end(sid)
                return sid, self._by_id[sid]
            sid = sid if sid and len(sid) == 32 else secrets.token_hex(16)
            self._by_id[sid] = Session()
            while len(self._by_id) > MAX_SESSIONS:
                self._by_id.popitem(last=False)
            return sid, self._by_id[sid]

    def reset(self, sid: str) -> Session:
        with self._lock:
            self._by_id[sid] = Session()
            return self._by_id[sid]
