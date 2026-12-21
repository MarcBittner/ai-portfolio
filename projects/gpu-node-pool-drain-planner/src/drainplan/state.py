from __future__ import annotations

import threading
from copy import deepcopy

from drainplan import audit, schedule
from drainplan.fleet import Node, build_fleet, workloads

_lock = threading.Lock()


class Desk:
    def __init__(self) -> None:
        self.nodes: list[Node] = build_fleet()
        self.approved: dict[str, list[str]] = {}
        self.log: list[dict] = []
        self.baseline_nodes = deepcopy(self.nodes)

    def findings(self) -> list[dict]:
        return audit.findings(self.nodes)

    def _find(self, fid: str) -> dict:
        for f in self.findings():
            if f["id"] == fid:
                return f
        raise KeyError(fid)

    def approve(self, fid: str, canary: bool) -> dict:
        f = self._find(fid)
        ids = f["nodes"]
        total = sum(n.gpus for n in self.nodes)
        limit = total * audit.LIMIT_PCT / 100
        if canary:
            pick, g = [], 0
            for n in sorted((n for n in self.nodes if n.id in ids), key=lambda n: (n.capacity == "on-demand", n.gpus, n.id)):
                if g + n.gpus > limit:
                    break
                pick.append(n.id)
                g += n.gpus
            ids = pick
        gpus = sum(n.gpus for n in self.nodes if n.id in ids)
        if not ids or gpus > limit:
            raise PermissionError(
                f"{fid} touches {gpus} of {total} GPUs ({100 * gpus / total:.1f}%), limit {audit.LIMIT_PCT:.0f}%; approve a canary batch instead")
        self.approved[fid] = ids
        self.log.append({"event": "approved", "finding": fid, "nodes": ids, "canary": canary})
        return {"approved": fid, "nodes": ids, "gpus": gpus, "pct": round(100 * gpus / total, 1)}

    def apply(self, fid: str) -> dict:
        if fid not in self.approved:
            raise PermissionError("not approved: apply is refused until a person approves this change")
        f = self._find(fid)
        before = schedule.place(self.nodes, workloads())["metrics"]
        attr, value = next(iter(f["change"]["sets"].items()))
        ids = self.approved.pop(fid)
        for n in self.nodes:
            if n.id in ids:
                setattr(n, attr, value)
        after = schedule.place(self.nodes, workloads())["metrics"]
        entry = {"event": "applied (simulated)", "finding": fid, "nodes": ids, "serial": 1}
        self.log.append(entry)
        return {"applied": fid, "nodes": ids, "before": before, "after": after}


DESK = Desk()
LOCK = _lock


def reset() -> None:
    global DESK
    DESK = Desk()
