"""Remediation options for a finding. Code builds each option as a list of operations, re-runs the policy engine on the patched state,
measures the blast radius and ranks them. Nothing here calls a model."""

from __future__ import annotations

import copy

from . import hcl
from .rules import evaluate
from .site import ALERT_EXPR, JUMP_CIDR, State, drift, pool_nodes

MAX_HOSTS = 50
MAX_TENANTS = 1


def _set(state: State, rid: str, path: str, value) -> None:
    node = state[rid]
    parts = path.split(".")
    for p in parts[:-1]:
        node = node[p]
    node[parts[-1]] = value


def apply(state: State, ops: list[dict]) -> State:
    out = copy.deepcopy(state)
    for op in ops:
        if op["op"] == "set":
            _set(out, op["id"], op["path"], copy.deepcopy(op["value"]))
        elif op["op"] == "delete":
            out.pop(op["id"], None)
        else:
            out[op["id"]] = copy.deepcopy(op["resource"])
    return out


def _alert(name: str, route: str) -> dict:
    return {"op": "add", "id": f"prometheus_rule.{name}", "resource": {"type": "prometheus_rule", "name": name, "expr": ALERT_EXPR[name], "severity": "page" if route == "oncall" else "ticket", "route": route, "tags": {"site": "campus-a"}}}


def options(desired: State, actual: State, f: dict) -> list[dict]:
    rid, rule, ev = f["resource"], f["rule"], f["evidence"]
    managed = rid in desired
    out: list[dict] = []
    if rule == "net-bmc-exposure":
        bmc_fw = [k for k, r in actual.items() if r["type"] == "firewall_rule" and r["dst"] == actual[rid]["dst"]]
        out = [
            {"id": "remove-rule", "title": "Remove the rule and let the module's jump-host rule stand", "kind": "module-change" if managed else "revert-drift", "ops": [{"op": "delete", "id": rid}], "preference": 1, "reversible": True, "hosts_disrupted": 0, "tenants_disrupted": 0,
             "why": "The rule is not in the module; it was added by hand during an incident. Removing it restores the declared state."},
            {"id": "narrow-source", "title": "Keep the rule but limit its source to the jump hosts", "kind": "unmanaged-edit", "ops": [{"op": "set", "id": rid, "path": "src", "value": [JUMP_CIDR]}], "preference": 2, "reversible": True, "hosts_disrupted": 0, "tenants_disrupted": 0,
             "why": "Closes the exposure but leaves a hand-made rule outside the code, so the same drift can recur."},
            {"id": "drop-all-bmc-rules", "title": "Remove every rule to the BMC network", "kind": "revert-drift", "ops": [{"op": "delete", "id": k} for k in bmc_fw], "preference": 3, "reversible": True, "hosts_disrupted": pool_nodes(actual), "tenants_disrupted": 2,
             "why": "Also removes the jump-host rule, so operators lose out-of-band access to every node."},
        ]
    elif rule == "net-tenant-isolation":
        want = desired[rid]["routes"] if managed else []
        tenant = ev["from_tenant"]
        nodes = sum(r["nodes"] for r in actual.values() if r["type"] == "bare_metal_pool" and r["tenant"] == tenant)
        out = [
            {"id": "restore-routes", "title": "Restore the declared route table", "kind": "revert-drift", "ops": [{"op": "set", "id": rid, "path": "routes", "value": want}], "preference": 1, "reversible": True, "hosts_disrupted": 0, "tenants_disrupted": 0,
             "why": "The cross-tenant route is not in the module; restoring the declared routes removes it and nothing else."},
            {"id": "add-deny-rule", "title": "Add a firewall deny between the two tenants", "kind": "unmanaged-edit",
             "ops": [{"op": "add", "id": "firewall_rule.deny_cross_tenant", "resource": {"type": "firewall_rule", "name": "deny_cross_tenant", "action": "deny", "src": [actual[f"net_segment.{tenant.replace('-', '_')}"]["cidr"]], "dst": f"net_segment.{ev['to_tenant'].replace('-', '_')}", "ports": [], "tags": {"site": "campus-a"}}}],
             "preference": 2, "reversible": True, "hosts_disrupted": 0, "tenants_disrupted": 0, "why": "Blocks traffic at a second layer but leaves the route in place, so the finding stays."},
            {"id": "delete-route-table", "title": "Delete the tenant's route table", "kind": "revert-drift", "ops": [{"op": "delete", "id": rid}], "preference": 3, "reversible": True, "hosts_disrupted": nodes, "tenants_disrupted": 1,
             "why": "Removes the route and also all of the tenant's connectivity."},
        ]
    elif rule == "weights-protection":
        strict = [{"op": "set", "id": rid, "path": "encryption", "value": "cmk"}, {"op": "set", "id": rid, "path": "kms_key", "value": f"kms_key.{actual[rid]['tenant'].replace('-', '_')}"}, {"op": "set", "id": rid, "path": "versioning", "value": True}]
        out = [
            {"id": "governance-lock", "title": "Customer key, versioning and a 30-day governance object lock", "kind": "module-change", "ops": [*strict, {"op": "set", "id": rid, "path": "object_lock", "value": {"mode": "governance", "days": 30}}], "preference": 1, "reversible": True, "hosts_disrupted": 0, "tenants_disrupted": 0,
             "why": "Meets every control and can still be loosened by a break-glass role if the lock is set wrongly."},
            {"id": "compliance-lock", "title": "Same, with a 365-day compliance object lock", "kind": "module-change", "ops": [*strict, {"op": "set", "id": rid, "path": "object_lock", "value": {"mode": "compliance", "days": 365}}], "preference": 2, "reversible": False, "hosts_disrupted": 0, "tenants_disrupted": 0,
             "why": "A compliance lock cannot be removed by anyone for its whole term, so a mistake is permanent."},
        ]
    elif rule == "win-patch-age":
        ring = actual[rid]
        pend = [{**k, "scheduled": True} for k in ring["pending_critical"]]
        hosts = ring["hosts"]
        out = [
            {"id": "staged-waves", "title": "Approve in waves (20, 100, 260 hosts) with a health gate between waves", "kind": "module-change",
             "ops": [{"op": "set", "id": rid, "path": "approval", "value": "auto-waves"}, {"op": "set", "id": rid, "path": "waves", "value": [20, 100, hosts - 120]}, {"op": "set", "id": rid, "path": "pending_critical", "value": pend}],
             "preference": 1, "reversible": True, "hosts_disrupted": 20, "tenants_disrupted": 0, "why": "The approval itself touches the 20-host wave; later waves promote only if the previous one is healthy."},
            {"id": "approve-all-now", "title": f"Approve for the whole ring now ({hosts} hosts)", "kind": "module-change",
             "ops": [{"op": "set", "id": rid, "path": "waves", "value": [hosts]}, {"op": "set", "id": rid, "path": "pending_critical", "value": pend}],
             "preference": 2, "reversible": True, "hosts_disrupted": hosts, "tenants_disrupted": 2, "why": "Clears the finding but reboots the whole ring at once."},
        ]
    elif rule == "obs-security-alerts":
        out = [
            {"id": "add-paging-alerts", "title": f"Add the {len(ev['missing_alerts'])} missing alerts, routed to on-call", "kind": "module-change", "ops": [_alert(a, "oncall") for a in ev["missing_alerts"]], "preference": 1, "reversible": True, "hosts_disrupted": 0, "tenants_disrupted": 0,
             "why": "A weights read spike and an out-of-band login should wake someone."},
            {"id": "add-ticket-alerts", "title": "Add the missing alerts as tickets only", "kind": "module-change", "ops": [_alert(a, "ticket") for a in ev["missing_alerts"]], "preference": 2, "reversible": True, "hosts_disrupted": 0, "tenants_disrupted": 0,
             "why": "Meets the rule but nobody is paged for a possible weights exfiltration."},
        ]
    return out


def gate(opt: dict) -> dict:
    reasons = []
    if opt["hosts_disrupted"] > MAX_HOSTS:
        reasons.append(f"disrupts {opt['hosts_disrupted']} hosts (limit {MAX_HOSTS})")
    if opt["tenants_disrupted"] > MAX_TENANTS:
        reasons.append(f"touches {opt['tenants_disrupted']} tenants (limit {MAX_TENANTS})")
    if not opt["reversible"]:
        reasons.append("cannot be rolled back")
    return {"allowed": not reasons, "reasons": reasons}


def _path(opt_kind: str, rtype: str) -> str:
    return f"{'modules/campus' if opt_kind == 'module-change' else 'sites/campus-a'}/{rtype}.tf"


def _plan(ops: list[dict], actual: State) -> str:
    add = sum(o["op"] == "add" for o in ops)
    dele = sum(o["op"] == "delete" for o in ops)
    chg = len({o["id"] for o in ops if o["op"] == "set"})
    return f"Plan: {add} to add, {chg} to change, {dele} to destroy."


def assess(desired: State, actual: State, f: dict, opt: dict) -> dict:
    new_actual = apply(actual, opt["ops"])
    new_desired = apply(desired, opt["ops"]) if opt["kind"] == "module-change" else desired
    before = {x["id"] for x in evaluate(actual)}
    after = {x["id"] for x in evaluate(new_actual)}
    touched = {o["id"] for o in opt["ops"]}
    left = [d["resource"] for d in drift(new_desired, new_actual) if d["resource"] in touched]
    diff = "".join(hcl.unified(_path(opt["kind"], (actual.get(i) or new_actual[i])["type"]), hcl.render(actual.get(i)), hcl.render(new_actual.get(i))) for i in dict.fromkeys(o["id"] for o in opt["ops"]) if actual.get(i) != new_actual.get(i))
    return {
        "id": opt["id"], "title": opt["title"], "why": opt["why"], "kind": opt["kind"], "preference": opt["preference"],
        "cleared": f["id"] not in after, "introduced": sorted(after - before), "leaves_drift": bool(left),
        "blast": {"hosts_disrupted": opt["hosts_disrupted"], "tenants_disrupted": opt["tenants_disrupted"], "reversible": opt["reversible"], "resources_changed": len(touched), "plan": _plan(opt["ops"], actual)},
        "gate": gate(opt), "diff": diff, "ops": opt["ops"],
    }


def rank_key(a: dict) -> tuple:
    return (not a["gate"]["allowed"], not a["cleared"], len(a["introduced"]), a["leaves_drift"], a["preference"])


def analyse(desired: State, actual: State, f: dict) -> dict:
    """Assess every option, rank them, and name the recommended one (or none)."""
    assessed = sorted((assess(desired, actual, f, o) for o in options(desired, actual, f)), key=rank_key)
    best = assessed[0] if assessed and not rank_key(assessed[0])[0] and assessed[0]["cleared"] and not assessed[0]["introduced"] else None
    return {"options": assessed, "recommended": best["id"] if best else None}


def pr_draft(f: dict, opt: dict, origin: str) -> dict:
    slug = f["resource"].split(".", 1)[-1].replace("_", "-")
    b = opt["blast"]
    where = "module change" if opt["kind"] == "module-change" else "revert to declared state" if opt["kind"] == "revert-drift" else "edit outside the module"
    title = f"{f['rule']}: {opt['title'][0].lower()}{opt['title'][1:]}"
    body = [
        f"Finding: {f['title']} ({f['severity']}) on {f['resource']}; origin: {origin}.",
        f"Change type: {where}. {b['plan']}",
        f"Blast radius: {b['hosts_disrupted']} hosts disrupted, {b['tenants_disrupted']} tenants, reversible: {'yes' if b['reversible'] else 'no'}.",
        f"Policy re-test on the patched state: finding {'cleared' if opt['cleared'] else 'still present'}, {len(opt['introduced'])} new findings.",
        "Rollback: restore the previous state version and re-run the pipeline.",
    ]
    return {"branch": f"fix/{f['rule']}-{slug}", "title": title, "body": body, "reviewers_required": 1 if b["reversible"] else 2}
