"""Find why probes fail, propose a fix for each cause, apply the fixes and re-run until the plan validates."""

from __future__ import annotations

import copy

from . import netmodel as nm
from . import planner as pl

CAUSES = {
    "POLICY-UNDEFINED-REF": ("Policy refers to a tag, group or host that is not defined", "A policy that references an undefined name is rejected by the control plane; the console error does not say which rule."),
    "ROUTE-NOT-APPROVED": ("Subnet router advertises a route nobody approved", "The router shows as connected, so the customer assumes the route works. A warning on advertised-but-unapproved routes would end this class of ticket."),
    "ROUTE-NOT-ADVERTISED": ("No subnet router advertises a route to the host", "Enabling forwarding and advertising routes are two separate steps in the router setup; the second is the one that gets skipped."),
    "ROUTE-OVERLAP": ("Overlapping address ranges send traffic to the wrong site", "Customers with overlapping private ranges need a documented pattern; a route-conflict view in the admin console would show it."),
    "ACL-PORT-MISSING": ("A rule matches the right source and destination but not the port", "Near-miss ports (5671 vs 5672) are easy to type and invisible in a rule list; a policy test that names the denied port would find them."),
    "ACL-NO-RULE": ("No rule allows a required flow", "Requirements and rules live in different documents; keeping them as tests next to the policy keeps them in step."),
    "TAG-MISSING": ("No device carries the tag the rule is written for", "Tagged devices are enrolled by hand; an inventory-versus-tag check at enrolment would catch the miss."),
    "OVER-BROAD": ("A rule allows access that a requirement forbids", "Temporary wildcard rules outlive the migration they were written for; an expiry on rules would remove them."),
}


def _cause(code: str, key: str, probes: list[str], **extra) -> dict:
    return {"code": code, "key": key, "title": CAUSES[code][0], "product_note": CAUSES[code][1], "probes": probes, **extra}


def diagnose(policy: dict, env: dict, requirements: list[dict], rows: list[dict] | None = None) -> list[dict]:
    rows = rows if rows is not None else pl.validate(policy, env, requirements)["probes"]
    found: dict[tuple, dict] = {}

    def add(code, key, pid, **extra):
        c = found.setdefault((code, key), _cause(code, key, [], **extra))
        c["probes"].append(pid)

    for ref in nm.check_refs(policy):
        add("POLICY-UNDEFINED-REF", ref["ref"], ref["where"], ref=ref["ref"], kind=ref["kind"], where=ref["where"])
    for p in rows:
        if p["pass"]:
            continue
        if p["kind"] == "deny":
            add("OVER-BROAD", str(p["acl_rule"]), p["id"], rule=p["acl_rule"])
            continue
        if p.get("unresolved"):
            add("TAG-MISSING" if p["unresolved"].startswith("tag:") else "ACL-NO-RULE", p["unresolved"], p["id"], tag=p["unresolved"])
            continue
        src = next(n for n in env["nodes"] if n["name"] == p["src"])
        dst_node = next((n for n in env["nodes"] if n["name"] == p["dst_node"]), None)
        res = nm.evaluate(policy, env, p)
        if res.route_state not in ("ok", "n/a"):
            if res.unapproved:
                for router, cidr in res.unapproved:
                    add("ROUTE-NOT-APPROVED", f"{router}:{cidr}", p["id"], router=router, cidr=cidr)
            elif res.route_state in ("misrouted", "ambiguous"):
                add("ROUTE-OVERLAP", p["network"], p["id"], network=p["network"], routers=res.routers)
            else:
                add("ROUTE-NOT-ADVERTISED", p["network"], p["id"], network=p["network"])
        if not res.acl_ok:
            if res.near_port:
                add("ACL-PORT-MISSING", f"{res.near_port[0]}:{res.near_port[1]}:{p['port']}", p["id"],
                    rule=res.near_port[0], dst_index=res.near_port[1], port=p["port"])
            else:
                add("ACL-NO-RULE", p["req"], p["id"], req=p["req"], src=src["name"], dst=dst_node["name"] if dst_node else p["dst_label"])
    return list(found.values())


def _apply(cause: dict, policy: dict, env: dict, requirements: list[dict]) -> list[str]:
    code, changes = cause["code"], []
    if code == "POLICY-UNDEFINED-REF":
        ref, kind = cause["ref"], cause["kind"]
        if kind == "tag":
            policy.setdefault("tagOwners", {})[ref] = ["autogroup:admin"]
        elif kind == "group":
            policy.setdefault("groups", {})[ref] = sorted(u for u, d in env["users"].items() if ref in d["groups"])
        elif kind == "host" and ref in env["hosts"]:
            policy.setdefault("hosts", {})[ref] = f"{env['hosts'][ref]['ip']}/32"
        changes.append(f"define {ref} in the policy")
    elif code == "ROUTE-NOT-APPROVED":
        node = next(n for n in env["nodes"] if n["name"] == cause["router"])
        owner = next((t for t in node["tags"]), "tag:router")
        policy.setdefault("autoApprovers", {}).setdefault("routes", {})[cause["cidr"]] = [owner]
        changes.append(f"autoApprovers.routes[{cause['cidr']}] = [{owner}] (or approve it once in the admin console)")
    elif code in ("ROUTE-NOT-ADVERTISED", "ROUTE-OVERLAP"):
        nets = {cause["network"]} | {env["routers"][r]["network"] for r in cause.get("routers", [])}
        for n in sorted(nets):
            routes = pl.minimal_routes(env, requirements, n)
            for rname, r in env["routers"].items():
                if r["network"] == n and routes:
                    r["advertise"] = list(routes)
                    for c in routes:
                        node = next(x for x in env["nodes"] if x["name"] == rname)
                        policy.setdefault("autoApprovers", {}).setdefault("routes", {}).setdefault(c, [node["tags"][0]])
                    changes.append(f"{rname}: meshctl set --advertise-routes={','.join(routes)}")
    elif code == "ACL-PORT-MISSING":
        entry = policy["acls"][cause["rule"]]["dst"][cause["dst_index"]]
        target, ports = nm.split_dst(entry)
        policy["acls"][cause["rule"]]["dst"][cause["dst_index"]] = f"{target}:{ports},{cause['port']}" if ports != "*" else entry
        changes.append(f"acls[{cause['rule']}].dst: {entry} -> {policy['acls'][cause['rule']]['dst'][cause['dst_index']]}")
    elif code == "ACL-NO-RULE":
        req = next(r for r in requirements if r["id"] == cause["req"])
        policy.setdefault("acls", []).append({"action": "accept", "src": [req["src"]],
                                              "dst": [f"{req['dst']}:{','.join(map(str, req['ports']))}"]})
        changes.append(f"add rule: {req['src']} -> {req['dst']}:{','.join(map(str, req['ports']))}")
    elif code == "TAG-MISSING":
        for n in env["nodes"]:
            if cause["tag"] in n["role_tags"] and cause["tag"] not in n["tags"]:
                n["tags"].append(cause["tag"])
                changes.append(f"{n['name']}: meshctl up --advertise-tags={cause['tag']}")
    elif code == "OVER-BROAD":
        rule = policy["acls"][cause["rule"]]
        changes.append(f"remove rule {cause['rule']} ({','.join(rule['src'])} -> {','.join(rule['dst'])}); required flows are re-added below if it was serving one")
        cause["_delete"] = cause["rule"]
    return changes


def repair(policy: dict, env: dict, requirements: list[dict], max_rounds: int = 6) -> dict:
    cur_p, cur_e = copy.deepcopy(policy), copy.deepcopy(env)
    before = pl.validate(cur_p, cur_e, requirements)
    passing_before = {r["id"] for r in before["probes"] if r["pass"]}
    steps = []
    for _ in range(max_rounds):
        causes = diagnose(cur_p, cur_e, requirements)
        if not causes:
            break
        changes: list[str] = []
        deletes = []
        for c in causes:
            changes += _apply(c, cur_p, cur_e, requirements)
            if "_delete" in c:
                deletes.append(c.pop("_delete"))
        for i in sorted(set(deletes), reverse=True):
            del cur_p["acls"][i]
        after = pl.validate(cur_p, cur_e, requirements)
        steps.append({"causes": [{k: v for k, v in c.items() if not k.startswith("_")} for c in causes], "changes": changes,
                      "passed": after["passed"], "total": after["total"]})
    final = pl.validate(cur_p, cur_e, requirements)
    regressions = sorted(passing_before - {r["id"] for r in final["probes"] if r["pass"]})
    return {"before": {"passed": before["passed"], "total": before["total"]}, "steps": steps, "policy": cur_p, "env": cur_e,
            "after": final, "regressions": regressions, "verified": final["ready"] and not regressions}
