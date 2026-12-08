"""Change proposals, blast-radius gate, approval and simulated apply."""

from __future__ import annotations

import copy
from dataclasses import dataclass, field
from datetime import UTC, datetime

from clusterplan.data import (
    API_QPS_CAPACITY,
    API_QPS_TARGET,
    GPU_ALLOCATABLE,
    MAX_BLAST_GPU_PCT,
    MAX_BLAST_PODS_PCT,
    MAX_BLAST_TENANTS,
    MODELS,
    Tenant,
    seed,
)
from clusterplan.detect import crd_conflicts, detect
from clusterplan.model import feasibility, host_load, recommend


def blast_radius(tenants: list[Tenant], names: list[str], gpus: int | None = None) -> dict:
    sel = [t for t in tenants if t.name in names]
    pods = sum(t.pods for t in sel)
    gpus = sum(t.gpu_quota for t in sel) if gpus is None else gpus
    pods_pct = round(100 * pods / sum(t.pods for t in tenants), 1)
    gpu_pct = round(100 * gpus / GPU_ALLOCATABLE, 1)
    reasons = []
    if len(sel) > MAX_BLAST_TENANTS:
        reasons.append(f"{len(sel)} tenants in one change (limit {MAX_BLAST_TENANTS})")
    if pods_pct > MAX_BLAST_PODS_PCT:
        reasons.append(f"{pods_pct}% of pods disrupted (limit {MAX_BLAST_PODS_PCT}%)")
    if gpu_pct > MAX_BLAST_GPU_PCT:
        reasons.append(f"{gpu_pct}% of GPUs disrupted (limit {MAX_BLAST_GPU_PCT}%)")
    return {"tenants": len(sel), "pods": pods, "pods_pct": pods_pct, "gpus": gpus,
            "gpu_pct": gpu_pct, "ok": not reasons, "reasons": reasons}


@dataclass
class Change:
    id: str
    title: str
    resolves: list[str]
    ops: list[dict]
    blast: dict
    status: str = "proposed"
    origin: str = "planner"

    def diff(self) -> list[str]:
        lines = []
        for op in self.ops:
            lines += [f"  tenant/{op['tenant']}:", f"-   {op['field']}: {op['from']}",
                      f"+   {op['field']}: {op['to']}"]
        return lines

    def to_dict(self) -> dict:
        return {"id": self.id, "title": self.title, "resolves": self.resolves,
                "ops": self.ops, "blast": self.blast, "status": self.status,
                "origin": self.origin, "diff": self.diff()}


def _move_ops(t: Tenant, target: str) -> list[dict]:
    ops = [{"tenant": t.name, "field": "model", "from": t.model, "to": target}]
    if target in ("kamaji", "dedicated"):
        ops.append({"tenant": t.name, "field": "nodepool", "from": t.nodepool,
                    "to": f"dedicated-{t.name}"})
    return ops


def _move_target(t: Tenant) -> str:
    rec = recommend(t)
    return "vcluster" if rec == "shared" else rec


def plan(tenants: list[Tenant]) -> list[Change]:
    """Smallest change set that clears every finding; findings that share a fix share a change."""
    work = copy.deepcopy(tenants)
    changes: list[Change] = []

    def add(title: str, resolves: list[str], ops: list[dict], names: list[str],
            gpus: int | None = None) -> None:
        changes.append(Change(f"C{len(changes) + 1}", title, resolves, ops,
                              blast_radius(tenants, names, gpus)))

    found = {f["id"] for f in detect(work)}
    if "api-saturation" in found:
        ops, names = [], []
        for t in sorted((t for t in work if t.model == "shared"), key=lambda t: -t.qps):
            if host_load(work)["host_qps"] <= API_QPS_CAPACITY * API_QPS_TARGET:
                break
            target = _move_target(t)
            ops += _move_ops(t, target)
            names.append(t.name)
            t.model = target
        resolves = ["api-saturation"]
        if "etcd-pressure" in found and "etcd-pressure" not in {f["id"] for f in detect(work)}:
            resolves.append("etcd-pressure")
        add(f"Move {', '.join(names)} off the shared control plane", resolves, ops, names)
    if "etcd-pressure" in {f["id"] for f in detect(work)}:
        t = max((t for t in work if t.model == "shared"), key=lambda t: t.objects)
        target = _move_target(t)
        add(f"Move {t.name} out of the shared etcd", ["etcd-pressure"],
            _move_ops(t, target), [t.name])
        t.model = target
    for _kind, ts in crd_conflicts(work):
        t = min(ts, key=lambda t: t.pods)
        target = _move_target(t)
        add(f"Move {t.name} to {target} so its CRD version stops colliding",
            ["crd-conflict"], _move_ops(t, target), [t.name])
        t.model = target
    for t in work:
        if t.hard_iso and (t.model in ("shared", "vcluster") or t.nodepool == "gpu-a"):
            target = recommend(t)
            add(f"Give {t.name} a {target} control plane on dedicated nodes",
                ["isolation-breach"], _move_ops(t, target), [t.name])
            t.model = target
            t.nodepool = f"dedicated-{t.name}"
    over = host_load(work)["gpu_quota"] - GPU_ALLOCATABLE
    if over > 0:
        ops, names, left = [], [], over
        for t in sorted((t for t in work if t.gpu_quota), key=lambda t: t.priority):
            if left <= 0:
                break
            cut = min(t.gpu_quota, left)
            ops.append({"tenant": t.name, "field": "gpu_quota", "from": t.gpu_quota,
                        "to": t.gpu_quota - cut})
            names.append(t.name)
            left -= cut
        add(f"Cut {over} GPUs of quota from the lowest-priority tenant", ["gpu-overcommit"],
            ops, names, gpus=over)
    return changes


def custom_change(tenants: list[Tenant], names: list[str], target: str, n: int) -> Change:
    if target not in MODELS:
        raise ValueError(f"unknown model {target!r}")
    sel = [t for t in tenants if t.name in names]
    if not sel or len(sel) != len(set(names)):
        raise ValueError("unknown tenant in request")
    for t in sel:
        why = feasibility(t, target)
        if why:
            raise ValueError(f"{t.name} cannot run as {target}: {why[0]}")
    ops = [op for t in sel for op in _move_ops(t, target)]
    return Change(f"X{n}", f"Move {', '.join(names)} to {target}", [], ops,
                  blast_radius(tenants, names), origin="manual")


def apply_ops(tenants: list[Tenant], ops: list[dict]) -> None:
    by = {t.name: t for t in tenants}
    for op in ops:
        setattr(by[op["tenant"]], op["field"], op["to"])


@dataclass
class Session:
    tenants: list[Tenant] = field(default_factory=seed)
    changes: dict[str, Change] = field(default_factory=dict)
    audit: list[dict] = field(default_factory=list)
    manual: int = 0

    def log(self, action: str, change_id: str, detail: str = "") -> None:
        self.audit.append({"seq": len(self.audit) + 1,
                           "ts": datetime.now(UTC).strftime("%H:%M:%S"),
                           "action": action, "change": change_id, "detail": detail})

    def analyze(self) -> list[dict]:
        self.changes = {c.id: c for c in plan(self.tenants)}
        found = detect(self.tenants)
        self.log("analyze", "-", f"{len(found)} findings, {len(self.changes)} changes proposed")
        return found

    def approve(self, cid: str) -> Change:
        c = self.changes[cid]
        if c.status != "proposed":
            raise PermissionError(f"{cid} is {c.status}; only a proposed change can be approved")
        if not c.blast["ok"]:
            raise PermissionError(
                f"{cid} blocked by blast-radius gate: " + "; ".join(c.blast["reasons"]))
        c.status = "approved"
        self.log("approve", cid, c.title)
        return c

    def apply(self, cid: str) -> Change:
        c = self.changes[cid]
        if c.status != "approved":
            raise PermissionError(f"{cid} is {c.status}: approval is required before apply")
        apply_ops(self.tenants, c.ops)
        c.status = "applied"
        self.log("apply (simulated)", cid, f"{len(c.ops)} field changes")
        return c

    def propose(self, names: list[str], target: str) -> Change:
        self.manual += 1
        c = custom_change(self.tenants, names, target, self.manual)
        self.changes[c.id] = c
        self.log("propose", c.id, f"{c.title}; gate {'pass' if c.blast['ok'] else 'BLOCK'}")
        return c
