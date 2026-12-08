"""Change proposals, blast-radius gate, approval and simulated apply."""

from __future__ import annotations

import copy
import math
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta

from buildout import feed
from buildout.data import (
    CARRIER_LEAD_DAYS,
    MAX_BLAST_CAPEX_PCT,
    MAX_BLAST_CORES_PCT,
    MAX_BLAST_RACKS,
    MAX_OVERSUB,
    PO,
    TODAY,
    UPLINK_GBPS,
    BurnIn,
    Rack,
    Site,
    seed,
)
from buildout.detect import detect, stuck_hosts
from buildout.model import (
    critical_po,
    fleet_cores,
    open_capex,
    oversub,
    power,
    resource_cost,
    resourced_arrival,
    slack_days,
)


@dataclass
class State:
    sites: list[Site]
    racks: list[Rack]
    pos: list[PO]
    burnin: list[BurnIn]

    @classmethod
    def fresh(cls) -> State:
        st = cls(*seed())
        feed.apply_feed(st.pos)
        return st

    def findings(self) -> list[dict]:
        return detect(self.sites, self.racks, self.pos, self.burnin)


def blast_radius(st: State, ops: list[dict]) -> dict:
    racks, cores, hosts, capex = set(), 0, 0, 0
    rk = {r.id: r for r in st.racks}
    po = {p.id: p for p in st.pos}
    for op in ops:
        k = op["kind"]
        if k in ("defer", "uplinks"):
            racks.add(op["rack"])
            cores += rk[op["rack"]].cores
            hosts += rk[op["rack"]].hosts
        elif k == "rma":
            racks.add(op["rack"])
            cores += rk[op["rack"]].cores_per_host
            hosts += 1
        elif k == "resource":
            capex += po[op["po"]].value
    cores_pct = round(100 * cores / fleet_cores(st.racks), 1)
    capex_pct = round(100 * capex / open_capex(st.pos), 1)
    reasons = []
    if len(racks) > MAX_BLAST_RACKS:
        reasons.append(f"{len(racks)} racks in one change (limit {MAX_BLAST_RACKS})")
    if cores_pct > MAX_BLAST_CORES_PCT:
        reasons.append(f"{cores_pct}% of fleet cores disrupted (limit {MAX_BLAST_CORES_PCT:g}%)")
    if capex_pct > MAX_BLAST_CAPEX_PCT:
        reasons.append(f"{capex_pct}% of open purchase orders re-sourced "
                       f"(limit {MAX_BLAST_CAPEX_PCT:g}%)")
    return {"racks": len(racks), "hosts": hosts, "cores": cores, "cores_pct": cores_pct,
            "capex_usd": capex, "capex_pct": capex_pct, "ok": not reasons, "reasons": reasons}


def diff_lines(op: dict) -> list[str]:
    k = op["kind"]
    if k == "resource":
        return [f"  po/{op['po']}:", f"-   vendor: {op['from_vendor']}",
                f"+   vendor: {op['to_vendor']}", f"-   arrival: {op['from_arrival']}",
                f"+   arrival: {op['to_arrival']}", f"+   extra cost: ${op['extra_usd']:,}"]
    if k == "defer":
        return [f"  rack/{op['rack']}:", "-   phase: 1 (energize at buildout)",
                "+   phase: 2 (energize when power is added)"]
    if k == "uplinks":
        return [f"  rack/{op['rack']}:", f"-   uplinks: {op['from']}",
                f"+   uplinks: {op['to']}", f"+   spine ports used: {op['spine_ports']}"]
    if k == "carrier":
        return [f"  site/{op['site']}:", f"-   carriers: {op['from']}",
                f"+   carriers: {op['to']} (cross-connect ready {op['ready']})"]
    return [f"  host/{op['host']}:", "-   state: burn-in", "+   state: rma (swap and re-burn)"]


@dataclass
class Change:
    id: str
    title: str
    resolves: list[str]
    ops: list[dict]
    blast: dict
    status: str = "proposed"
    origin: str = "planner"

    def to_dict(self) -> dict:
        return {"id": self.id, "title": self.title, "resolves": self.resolves, "ops": self.ops,
                "blast": self.blast, "status": self.status, "origin": self.origin,
                "diff": [ln for op in self.ops for ln in diff_lines(op)]}


def resource_op(po: PO) -> dict:
    return {"kind": "resource", "po": po.id, "from_vendor": po.vendor,
            "to_vendor": po.alt_vendor, "from_arrival": po.arrival.isoformat(),
            "to_arrival": resourced_arrival(po).isoformat(), "extra_usd": resource_cost(po)}


def apply_op(st: State, op: dict) -> None:
    k = op["kind"]
    if k == "resource":
        p = next(p for p in st.pos if p.id == op["po"])
        p.vendor, p.lead_days, p.slip_days, p.resourced = (
            p.alt_vendor, p.alt_lead_days, 0, True)
        p.unit_usd = round(p.unit_usd * (1 + p.alt_premium_pct / 100))
    elif k == "defer":
        next(r for r in st.racks if r.id == op["rack"]).phase = 2
    elif k == "uplinks":
        r = next(r for r in st.racks if r.id == op["rack"])
        r.uplinks = op["to"]
        next(s for s in st.sites if s.id == r.site).spine_free -= op["spine_ports"]
    elif k == "carrier":
        s = next(s for s in st.sites if s.id == op["site"])
        s.carriers = op["to"]
    else:
        next(b for b in st.burnin if b.host == op["host"]).state = "rma"


def plan(st: State) -> list[Change]:
    """Smallest change set that clears every finding."""
    work = copy.deepcopy(st)
    changes: list[Change] = []

    def add(title: str, resolves: list[str], ops: list[dict]) -> None:
        changes.append(Change(f"C{len(changes) + 1}", title, resolves, ops,
                              blast_radius(st, ops)))

    for s in work.sites:
        ops = []
        while slack_days(s, work.pos) < 0:
            c = critical_po(s, work.pos)
            if c.resourced:
                break
            ops.append(resource_op(c))
            apply_op(work, ops[-1])
        if ops:
            add(f"Re-source {', '.join(o['po'] for o in ops)} to the second vendor so {s.id} "
                f"is rack-ready by its need-by date", ["schedule-slip"], ops)
    for s in work.sites:
        p = power(s, work.racks)
        if p["load_kw"] > p["limit_kw"]:
            ops = []
            for r in sorted((r for r in work.racks if r.site == s.id and r.phase == 1),
                            key=lambda r: -r.priority):
                if power(s, work.racks)["load_kw"] <= p["limit_kw"]:
                    break
                ops.append({"kind": "defer", "rack": r.id})
                apply_op(work, ops[-1])
            add(f"Hold {', '.join(o['rack'] for o in ops)} at phase 2 so {s.id} survives "
                f"the loss of a feed", ["power-n1"], ops)
    for r in work.racks:
        if oversub(r) > MAX_OVERSUB:
            site = next(s for s in work.sites if s.id == r.site)
            need = math.ceil(r.hosts * r.host_gbps / (MAX_OVERSUB * UPLINK_GBPS))
            add_ports = need - r.uplinks
            if add_ports > site.spine_free:
                continue
            op = {"kind": "uplinks", "rack": r.id, "from": r.uplinks, "to": need,
                  "spine_ports": add_ports}
            add(f"Add {add_ports} uplinks to {r.id}", ["oversubscription"], [op])
            apply_op(work, op)
    for s in work.sites:
        if s.carriers < 2:
            ready = (TODAY + timedelta(days=CARRIER_LEAD_DAYS)).isoformat()
            op = {"kind": "carrier", "site": s.id, "from": s.carriers, "to": s.carriers + 1,
                  "ready": ready}
            add(f"Order a second carrier cross-connect for {s.id}", ["single-carrier"], [op])
            apply_op(work, op)
    bad = stuck_hosts(work.burnin)
    if bad:
        ops = [{"kind": "rma", "host": b.host, "rack": b.rack} for b in bad]
        add(f"Open RMAs for {len(bad)} hosts in {bad[0].rack}", ["stuck-burnin"], ops)
    return changes


def resource_proposal(st: State, ids: list[str], n: int) -> Change:
    pos = [p for p in st.pos if p.id in ids and not p.delivered and not p.resourced]
    if not pos or len(pos) != len(set(ids)):
        raise ValueError("every purchase order must be open and not already re-sourced")
    ops = [resource_op(p) for p in pos]
    return Change(f"X{n}", f"Re-source {', '.join(ids)} to the second vendor", [], ops,
                  blast_radius(st, ops), origin="manual")


@dataclass
class Session:
    state: State = field(default_factory=State.fresh)
    changes: dict[str, Change] = field(default_factory=dict)
    audit: list[dict] = field(default_factory=list)
    manual: int = 0

    def log(self, action: str, change_id: str, detail: str = "") -> None:
        self.audit.append({"seq": len(self.audit) + 1,
                           "ts": datetime.now(UTC).strftime("%H:%M:%S"),
                           "action": action, "change": change_id, "detail": detail})

    def analyze(self) -> list[dict]:
        self.changes = {c.id: c for c in plan(self.state)}
        found = self.state.findings()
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
        for op in c.ops:
            apply_op(self.state, op)
        c.status = "applied"
        self.log("apply (simulated)", cid, f"{len(c.ops)} operations")
        return c

    def propose(self, ids: list[str]) -> Change:
        self.manual += 1
        c = resource_proposal(self.state, ids, self.manual)
        self.changes[c.id] = c
        self.log("propose", c.id, f"{c.title}; gate {'pass' if c.blast['ok'] else 'BLOCK'}")
        return c
