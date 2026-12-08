"""Change proposals, blast-radius gate, approval and simulated apply."""

from __future__ import annotations

import copy
import math
import re
from dataclasses import dataclass, field
from datetime import UTC, datetime

from farm.data import MAX_BLAST_FLEET_PCT, MAX_BLAST_POOLS, Pool, seed_pools
from farm.detect import detect
from farm.flaky import HIGH_DENSITY, history
from farm.sim import simulate

FIELDS = ("warm_min", "max_workers", "slots_per_worker", "spot_share", "image")


def fmt_images(images: dict[str, int]) -> str:
    return ", ".join(f"{k}:{v}" for k, v in sorted(images.items()))


def fleet(pools: list[Pool]) -> int:
    return sum(p.max_workers for p in pools)


def touched(pool: Pool, op: dict) -> int:
    f = op["field"]
    if f in ("warm_min", "max_workers"):
        return abs(int(op["to"]) - int(op["from"]))
    if f == "slots_per_worker":
        return pool.max_workers
    if f == "spot_share":
        return round(abs(float(op["to"]) - float(op["from"])) * pool.max_workers)
    return sum(n for k, n in pool.images.items() if k != op["to_image"])


def blast_radius(pools: list[Pool], ops: list[dict]) -> dict:
    by = {p.name: p for p in pools}
    per: dict[str, int] = {}
    for op in ops:
        p = by[op["pool"]]
        per[p.name] = max(per.get(p.name, 0), min(touched(p, op), p.max_workers))
    workers = sum(per.values())
    pct = round(100 * workers / fleet(pools), 1)
    reasons = []
    if len(per) > MAX_BLAST_POOLS:
        reasons.append(f"{len(per)} pools in one change (limit {MAX_BLAST_POOLS})")
    if pct > MAX_BLAST_FLEET_PCT:
        reasons.append(f"{workers} workers touched = {pct}% of the fleet "
                       f"(limit {MAX_BLAST_FLEET_PCT:.0f}%)")
    return {"pools": len(per), "workers": workers, "fleet": fleet(pools), "fleet_pct": pct,
            "ok": not reasons, "reasons": reasons}


def apply_ops(pools: list[Pool], ops: list[dict]) -> None:
    by = {p.name: p for p in pools}
    for op in ops:
        p = by[op["pool"]]
        f = op["field"]
        if f == "image":
            p.images = {op["to_image"]: sum(p.images.values())}
        else:
            setattr(p, f, op["to"])


def _op(p: Pool, field_: str, to, shown_from=None, shown_to=None, **extra) -> dict:
    cur = fmt_images(p.images) if field_ == "image" else getattr(p, field_)
    return {"pool": p.name, "field": field_, "from": cur if shown_from is None else shown_from,
            "to": to if shown_to is None else shown_to, **extra}


def _smallest(p: Pool, field_: str, values, ok) -> int | None:
    for v in values:
        q = copy.deepcopy(p)
        setattr(q, field_, v)
        if ok(simulate(q)):
            return v
    return None


def effect(before: list[Pool], after: list[Pool], pool_names: set[str]) -> list[str]:
    lines = []
    rb, ra = ({r["pool"]: r for r in simulate_pools(x)} for x in (before, after))
    for n in sorted(pool_names):
        b, a = rb[n], ra[n]
        if (b["wait_p95_s"], b["utilization"], b["cost_month_usd"]) == (
                a["wait_p95_s"], a["utilization"], a["cost_month_usd"]):
            continue
        lines.append(f"{n}: p95 wait {b['wait_p95_s']}s -> {a['wait_p95_s']}s; "
                     f"utilization {b['utilization']:.1%} -> {a['utilization']:.1%}; "
                     f"cost/month ${b['cost_month_usd']:,.0f} -> ${a['cost_month_usd']:,.0f}")
    hb, ha = history(before), history(after)
    for n in sorted(pool_names):
        fb = sum(r.failed for r in hb if r.pool == n)
        fa = sum(r.failed for r in ha if r.pool == n)
        if fb != fa:
            lines.append(f"{n}: failed sessions in the replayed history {fb} -> {fa}")
    return lines


def simulate_pools(pools: list[Pool]) -> list[dict]:
    return [simulate(p) for p in pools]


@dataclass
class Change:
    id: str
    title: str
    resolves: list[str]
    ops: list[dict]
    blast: dict
    effect: list[str] = field(default_factory=list)
    status: str = "proposed"
    origin: str = "planner"

    def diff(self) -> list[str]:
        lines = []
        for op in self.ops:
            lines += [f"  pool/{op['pool']}:", f"-   {op['field']}: {op['from']}",
                      f"+   {op['field']}: {op['to']}"]
        return lines

    def to_dict(self) -> dict:
        return {"id": self.id, "title": self.title, "resolves": self.resolves, "ops": self.ops,
                "blast": self.blast, "effect": self.effect, "status": self.status,
                "origin": self.origin, "diff": self.diff()}


def plan(pools: list[Pool]) -> list[Change]:
    work = copy.deepcopy(pools)
    by = {p.name: p for p in work}
    changes: list[Change] = []

    def add(finding_id: str, title: str, ops: list[dict]) -> None:
        before = copy.deepcopy(work)
        blast = blast_radius(pools, ops)
        apply_ops(work, ops)
        changes.append(Change(f"C{len(changes) + 1}", title, [finding_id], ops, blast,
                              effect(before, work, {o["pool"] for o in ops})))

    order = {"queue-bottleneck": 0, "cold-start-tax": 1, "idle-capacity": 2, "flaky-image": 3,
             "flaky-density": 4}
    for f in sorted(detect(pools), key=lambda f: (order[f["id"]], f["pool"])):
        p = by[f["pool"]]
        if f["id"] == "queue-bottleneck":
            n = _smallest(p, "max_workers", range(p.max_workers + 1, p.max_workers + 41),
                          lambda r, p=p: r["wait_p95_s"] <= p.wait_slo_s)
            if n:
                add(f["id"], f"Raise {p.name} to {n} workers", [_op(p, "max_workers", n)])
        elif f["id"] == "cold-start-tax":
            n = _smallest(p, "warm_min", range(p.warm_min, p.max_workers + 1),
                          lambda r, p=p: r["wait_p95_s"] <= p.wait_slo_s)
            if n is not None:
                add(f["id"], f"Keep {n} {p.name} workers warm", [_op(p, "warm_min", n)])
        elif f["id"] == "idle-capacity":
            n = _smallest(p, "warm_min", range(1, p.warm_min + 1),
                          lambda r, p=p: r["wait_p95_s"] <= p.wait_slo_s)
            if n is not None and n < p.warm_min:
                add(f["id"], f"Drop always-on {p.name} workers from {p.warm_min} to {n}",
                    [_op(p, "warm_min", n)])
        elif f["id"] == "flaky-image":
            good = max((k for k in p.images if k != f["cluster"]["value"]),
                       key=lambda k: p.images[k])
            add(f["id"], f"Roll {p.name} back from {f['cluster']['value']} to {good}",
                [_op(p, "image", good, to_image=good,
                     shown_to=f"{good}:{sum(p.images.values())}")])
        elif f["id"] == "flaky-density":
            slots = HIGH_DENSITY - 1
            warm = min(p.max_workers, math.ceil(p.warm_min * p.slots_per_worker / slots))
            ops = [_op(p, "slots_per_worker", slots)]
            if warm != p.warm_min:
                ops.append(_op(p, "warm_min", warm))
            add(f["id"], f"Cap {p.name} at {slots} emulators per worker", ops)
    return changes


def custom_change(pools: list[Pool], pool: str, field_: str, to: str, n: int) -> Change:
    p = next((x for x in pools if x.name == pool), None)
    if p is None:
        raise ValueError(f"unknown pool {pool!r}")
    if field_ not in FIELDS:
        raise ValueError(f"field must be one of {', '.join(FIELDS)}")
    if field_ == "spot_share":
        try:
            val = float(to)
        except ValueError:
            raise ValueError(f"invalid value {to!r} for {field_}") from None
        if not 0 <= val <= 1:
            raise ValueError("spot_share must be between 0 and 1")
        if not p.spot_ok and val > 0:
            raise ValueError(f"{pool} cannot run on spot capacity")
        op = _op(p, field_, val)
    elif field_ == "image":
        if not re.fullmatch(r"[a-z0-9][a-z0-9.-]*", to):
            raise ValueError(f"invalid value {to!r} for {field_}")
        op = _op(p, field_, to, to_image=to, shown_to=f"{to}:{sum(p.images.values())}")
    else:
        if not to.isdigit():
            raise ValueError(f"invalid value {to!r} for {field_}")
        val = int(to)
        if field_ != "warm_min" and val < 1:
            raise ValueError(f"{field_} must be at least 1")
        if field_ == "warm_min" and val > p.max_workers:
            raise ValueError(f"warm_min {val} exceeds max_workers {p.max_workers}")
        if field_ == "max_workers" and val < p.warm_min:
            raise ValueError(f"max_workers {val} is below warm_min {p.warm_min}")
        op = _op(p, field_, val)
    after = copy.deepcopy(pools)
    apply_ops(after, [op])
    return Change(f"X{n}", f"Set {pool} {field_} to {to}", [], [op],
                  blast_radius(pools, [op]), effect(pools, after, {pool}), origin="manual")


@dataclass
class Session:
    pools: list[Pool] = field(default_factory=seed_pools)
    changes: dict[str, Change] = field(default_factory=dict)
    audit: list[dict] = field(default_factory=list)
    manual: int = 0

    def log(self, action: str, change_id: str, detail: str = "") -> None:
        self.audit.append({"seq": len(self.audit) + 1,
                           "ts": datetime.now(UTC).strftime("%H:%M:%S"),
                           "action": action, "change": change_id, "detail": detail})

    def analyze(self) -> list[dict]:
        self.changes = {c.id: c for c in plan(self.pools)}
        found = detect(self.pools)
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
        apply_ops(self.pools, c.ops)
        c.status = "applied"
        self.log("apply (simulated)", cid, f"{len(c.ops)} field changes")
        return c

    def propose(self, pool: str, field_: str, to: str) -> Change:
        self.manual += 1
        c = custom_change(self.pools, pool, field_, to, self.manual)
        self.changes[c.id] = c
        self.log("propose", c.id, f"{c.title}; gate {'pass' if c.blast['ok'] else 'BLOCK'}")
        return c

