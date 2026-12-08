"""Proposed changes: blast-radius check, human approval, simulated apply, audit log."""

from __future__ import annotations

import itertools
import time
from typing import Any

from .data import GPUS_PER_NODE, fresh

MAX_OFFLINE_FRACTION = 0.40


class Store:
    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        self.fleet = fresh()
        self.changes: dict[str, dict[str, Any]] = {}
        self.audit: list[dict[str, Any]] = []
        self._ids = itertools.count(1)

    def _log(self, change: str, event: str, who: str = "system") -> None:
        self.audit.append(
            {"t": time.strftime("%H:%M:%S"), "change": change, "event": event, "who": who}
        )

    def node(self, nid: str) -> dict[str, Any] | None:
        return next((n for n in self.fleet["nodes"] if n["id"] == nid), None)

    def blast(self, node_ids: list[str]) -> dict[str, Any]:
        nodes = [n for n in self.fleet["nodes"] if n["id"] in node_ids]
        already = [n for n in self.fleet["nodes"] if n["state"] != "active"]
        new = [n for n in nodes if n["state"] == "active"]
        total = len(self.fleet["nodes"])
        offline = (len(already) + len(new)) / total
        jobs = [j["id"] for n in new for j in n["jobs"]]
        ok = offline <= MAX_OFFLINE_FRACTION
        return {
            "nodes": [n["id"] for n in nodes],
            "gpus": len(new) * GPUS_PER_NODE,
            "jobs": jobs,
            "offline_after_pct": round(offline * 100, 1),
            "limit_pct": int(MAX_OFFLINE_FRACTION * 100),
            "allowed": ok,
            "reason": ""
            if ok
            else f"would leave {round(offline * 100)}% of nodes out of service (limit {int(MAX_OFFLINE_FRACTION * 100)}%)",
        }

    def propose(
        self, kind: str, node_ids: list[str], summary: str, finding: str | None = None
    ) -> dict[str, Any]:
        cid = f"CHG-{next(self._ids):03d}"
        b = self.blast(node_ids)
        c = {
            "id": cid,
            "kind": kind,
            "nodes": node_ids,
            "summary": summary,
            "finding": finding,
            "blast": b,
            "diff": [f"{n}: state active -> drained, then {kind}" for n in node_ids],
            "status": "pending" if b["allowed"] else "blocked",
        }
        self.changes[cid] = c
        self._log(cid, f"proposed: {summary}")
        if not b["allowed"]:
            self._log(cid, f"blocked by blast-radius check: {b['reason']}")
        return c

    def decide(self, cid: str, approve: bool, who: str) -> dict[str, Any]:
        c = self.changes[cid]
        if c["status"] != "pending":
            raise ValueError(f"{cid} is {c['status']}, not pending")
        c["status"] = "approved" if approve else "rejected"
        self._log(cid, c["status"], who)
        return c

    def apply(self, cid: str) -> dict[str, Any]:
        c = self.changes[cid]
        if c["status"] != "approved":
            raise PermissionError(f"{cid} is {c['status']}: approval is required before apply")
        b = self.blast(c["nodes"])
        if not b["allowed"]:
            c["status"] = "blocked"
            self._log(cid, f"blocked at apply: {b['reason']}")
            return c
        for nid in c["nodes"]:
            self.node(nid)["state"] = "drained"
        c["status"] = "applied (simulated)"
        self._log(cid, f"applied in simulation: {', '.join(c['nodes'])} drained")
        return c


STORE = Store()
