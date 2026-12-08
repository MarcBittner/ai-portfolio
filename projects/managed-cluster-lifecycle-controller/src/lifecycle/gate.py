"""Admission, dry-run planning and the approval gate. The agent and the UI both go through here."""

import copy
import itertools
import re

from lifecycle import world as W

NAME = re.compile(r"^[a-z][a-z0-9-]{2,30}$")
_ids = itertools.count(1)


def is_agent(actor: str) -> bool:
    return actor.startswith("agent:")


def admit(w: W.World, tenant: str, change: dict, actor: str, confirm: str = "") -> list[dict]:
    """Validating admission. Returns violations; empty means the change may be applied."""
    out: list[dict] = []

    def no(code: str, msg: str) -> None:
        out.append({"code": code, "message": msg})

    kind, name = change["kind"], change["cluster"]
    c = w.get(tenant, name)
    if kind == "create":
        if not NAME.match(name):
            no("invalid_name", "names are 3-31 characters: lowercase letters, digits, dashes")
        if c:
            no("already_exists", f"{name} already exists")
        if change["version"] not in W.SUPPORTED:
            no("unsupported_version", f"{change['version']} is not supported ({', '.join(W.SUPPORTED)})")
        hosts = W.CP_HOSTS + sum(s for s, _ in change["pools"].values())
        if w.tenant_hosts(tenant) + hosts > W.TENANT_QUOTA:
            no("quota_exceeded", f"{hosts} hosts would take {tenant} over its {W.TENANT_QUOTA}-host quota "
                                 f"({w.tenant_hosts(tenant)} in use)")
        return out
    if not c:
        no("not_found", f"no cluster {name} in tenant {tenant}")
        return out
    if c.deleting:
        no("deleting", f"{name} is being deleted; no further changes are accepted")
        return out
    if kind == "upgrade":
        v = change["version"]
        if v not in W.SUPPORTED:
            no("unsupported_version", f"{v} is not supported ({', '.join(W.SUPPORTED)})")
        elif W.minor(v) < W.minor(c.version):
            no("downgrade", f"{name} is on {c.version}; downgrades are not supported")
        elif W.minor(v) == W.minor(c.version):
            no("no_change", f"{name} is already on {v}")
        elif W.minor(v) - W.minor(c.version) > 1:
            no("version_skew", f"{c.version} to {v} skips a minor; upgrade one minor at a time "
                               f"(next is 1.{W.minor(c.version) + 1})")
        if c.observed != c.generation:
            no("change_in_progress", f"{name} is still reconciling generation {c.generation}")
    elif kind == "scale":
        p = c.pools.get(change["pool"])
        if not p:
            no("unknown_pool", f"{name} has no pool {change['pool']} (pools: {', '.join(c.pools)})")
        else:
            n = change["size"]
            if n < p.min_ready:
                no("below_min_ready", f"pool {p.name} must keep {p.min_ready} ready nodes; {n} is below that")
            if n > 16:
                no("pool_too_large", "a pool is limited to 16 nodes")
            extra = n - p.size
            if extra > 0 and w.tenant_hosts(tenant) + extra > W.TENANT_QUOTA:
                no("quota_exceeded", f"+{extra} hosts would take {tenant} over its {W.TENANT_QUOTA}-host quota")
            if extra == 0:
                no("no_change", f"pool {p.name} is already {n}")
    elif kind == "delete":
        if is_agent(actor):
            no("agent_cannot_delete", "agents may propose a deletion but never execute one")
        if c.protected and confirm != name:
            no("confirm_name", f"{name} is protected: type its exact name to confirm deletion")
    return out


def risk(w: W.World, tenant: str, change: dict) -> str:
    c = w.get(tenant, change["cluster"])
    kind = change["kind"]
    if kind == "delete" or (kind == "upgrade" and c and c.env == "prod"):
        return "high"
    if kind == "upgrade" or (kind == "scale" and c and change["size"] < c.pools[change["pool"]].size):
        return "medium"
    return "low"


def _apply_spec(w: W.World, tenant: str, change: dict) -> None:
    kind, name = change["kind"], change["cluster"]
    if kind == "create":
        pools = {n: (s, m) for n, (s, m) in change["pools"].items()}
        W.provision(w, tenant, name, change.get("env", "dev"), change["version"], pools)
        return
    c = w.get(tenant, name)
    if kind == "upgrade":
        c.version = change["version"]
    elif kind == "scale":
        c.pools[change["pool"]].size = change["size"]
    elif kind == "delete":
        c.deleting, c.finalizers, c.hosts_at_delete = True, list(W.FINALIZERS), c.hosts()
    c.generation += 1


def dry_run(w: W.World, tenant: str, change: dict) -> dict:
    """The plan is what the real controller does on a copy of the world, not a separate estimate."""
    twin = copy.deepcopy(w)
    twin.events.clear()
    before = twin.free()
    _apply_spec(twin, tenant, change)
    low, ticks, blocked = before, 0, None
    for _ in range(120):
        moved = False
        for key in sorted(twin.clusters):
            c = twin.clusters.get(key)
            if c:
                m, _ev = twin.step(c)
                moved = moved or m
        low = min(low, twin.free())
        if not moved:
            break
        ticks += 1
    c = twin.get(tenant, change["cluster"])
    if c and c.condition["status"] == "False":
        blocked = c.condition["reason"]
    steps: dict[str, int] = {}
    for e in twin.events:
        if e["cluster"] == change["cluster"]:
            steps[e["action"]] = steps.get(e["action"], 0) + 1
    return {"ticks": ticks, "steps": steps, "peak_extra_hosts": before - low, "free_after": twin.free(),
            "would_block": blocked, "invariant_violations": twin.invariants()}


def propose(w: W.World, tenant: str, requester: str, change: dict, note: str = "") -> dict:
    violations = admit(w, tenant, change, "human:preview")
    plan = dry_run(w, tenant, change) if not [v for v in violations if v["code"] not in ("confirm_name",)] else None
    pid = f"P-{next(_ids):04d}"
    prop = {"id": pid, "tenant": tenant, "requester": requester, "change": change, "note": note,
            "risk": risk(w, tenant, change), "violations": violations, "plan": plan,
            "state": "refused" if [v for v in violations if v["code"] != "confirm_name"] else "pending",
            "approvals": [], "log": []}
    w.proposals[pid] = prop
    w.audit.append({"proposal": pid, "actor": requester, "event": "proposed", "state": prop["state"]})
    return prop


def _prop(w: W.World, tenant: str, pid: str) -> dict | None:
    p = w.proposals.get(pid)
    return p if p and p["tenant"] == tenant else None


def decide(w: W.World, tenant: str, pid: str, approver: str, decision: str) -> dict:
    p = _prop(w, tenant, pid)
    if not p:
        return {"ok": False, "code": "not_found", "reason": "no such proposal in this tenant"}

    def refuse(code: str, reason: str) -> dict:
        w.audit.append({"proposal": pid, "actor": approver, "event": f"decide:{decision}", "state": f"refused:{code}"})
        return {"ok": False, "code": code, "reason": reason, "proposal": p}

    if p["state"] not in ("pending", "approved"):
        return refuse("not_open", f"proposal is {p['state']}")
    if is_agent(approver):
        return refuse("agent_cannot_approve", "agents can propose but never approve")
    if approver == p["requester"]:
        return refuse("self_approval", "the requester cannot approve their own change")
    if not approver.startswith("human:"):
        return refuse("unknown_actor", "approvers are named human:<id>")
    p["state"] = "approved" if decision == "approve" else "rejected"
    if decision == "approve":
        p["approvals"].append(approver)
    w.audit.append({"proposal": pid, "actor": approver, "event": f"decide:{decision}", "state": p["state"]})
    return {"ok": True, "proposal": p}


def apply(w: W.World, tenant: str, pid: str, actor: str, confirm: str = "") -> dict:
    p = _prop(w, tenant, pid)
    if not p:
        return {"ok": False, "code": "not_found", "reason": "no such proposal in this tenant"}
    if p["state"] != "approved":
        return {"ok": False, "code": "not_approved", "reason": f"proposal is {p['state']}; it must be approved first"}
    v = admit(w, tenant, p["change"], actor, confirm)
    if v:
        w.audit.append({"proposal": pid, "actor": actor, "event": "apply", "state": f"refused:{v[0]['code']}"})
        return {"ok": False, "code": v[0]["code"], "reason": v[0]["message"], "violations": v}
    _apply_spec(w, tenant, p["change"])
    p["state"] = "applied"
    w.audit.append({"proposal": pid, "actor": actor, "event": "apply", "state": "applied"})
    return {"ok": True, "proposal": p}
