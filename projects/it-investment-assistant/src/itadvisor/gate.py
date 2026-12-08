"""Nothing is changed by advice. A change is proposed, checked against the graph, approved by a person, simulated
and logged."""

from __future__ import annotations

import itertools
import threading

from .graph import Graph

MAX_LOG = 100


class Gate:
    def __init__(self) -> None:
        self._ids = itertools.count(1)
        self._lock = threading.Lock()
        self.log: dict[int, dict] = {}

    def propose(self, g: Graph, asset: str, action: str) -> dict:
        blockers = g.direct_dependents(asset) if action in ("retire", "consolidate") else []
        with self._lock:
            pid = next(self._ids)
            self.log[pid] = {"id": pid, "asset": asset, "action": action, "blockers": blockers,
                             "status": "blocked" if blockers else "awaiting approval",
                             "note": (f"{', '.join(blockers)} still depend on {asset}: move them first" if blockers else
                                      "no system depends on it; a person must approve")}
            while len(self.log) > MAX_LOG:
                del self.log[next(iter(self.log))]
            return dict(self.log[pid])

    def decide(self, pid: int, approve: bool) -> dict:
        with self._lock:
            p = self.log[pid]
            if p["status"] != "awaiting approval":
                raise ValueError(f"proposal is {p['status']}")
            p["status"] = "simulated" if approve else "rejected"
            done = f"dry run only: {p['action']} {p['asset']} recorded, nothing touched"
            p["note"] = done if approve else "rejected by reviewer"
            return dict(p)
