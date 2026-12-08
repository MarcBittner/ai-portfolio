"""Plan generation, validation and risk derivation. Code decides; the model only narrates."""

from __future__ import annotations

import copy
import ipaddress
import json

from . import netmodel as nm
from . import reqs as rq

CLOUD_PREREQ = {
    "aws": ["aws ec2 modify-instance-attribute --instance-id <router-instance> --no-source-dest-check",
            "add a VPC route-table entry for the mesh range 100.64.0.0/10 pointing at the router instance"],
    "gcp": ["gcloud compute instances describe <router-vm> --format='value(canIpForward)'   # must be True; set at creation",
            "add a VPC route for 100.64.0.0/10 with the router VM as next hop"],
    "azure": ["az network nic update -g <rg> -n <router-nic> --ip-forwarding true",
              "add a user-defined route for 100.64.0.0/10 with next hop type VirtualAppliance"],
    "onprem": ["add a static route for 100.64.0.0/10 on the core switch via the router host"],
}


def minimal_routes(env: dict, reqs: list[dict], network: str) -> list[str]:
    nets = set()
    for r in reqs:
        h = env["hosts"].get(r["dst"])
        if r["kind"] == "allow" and h and h["network"] == network:
            nets.add(str(ipaddress.ip_network(f"{h['ip']}/24", strict=False)))
    return sorted(nets)


def _members(env: dict, group: str) -> list[str]:
    return sorted(u for u, d in env["users"].items() if group in d["groups"])


def generate(env: dict, reqs: list[dict]) -> tuple[dict, dict, list[dict]]:
    env2 = copy.deepcopy(env)
    policy: dict = {"groups": {}, "tagOwners": {}, "hosts": {}, "acls": [], "autoApprovers": {"routes": {}}}
    by_src: dict[str, list[str]] = {}
    for r in reqs:
        if r["src"].startswith("group:"):
            policy["groups"][r["src"]] = _members(env, r["src"])
        for sel in (r["src"], r["dst"]):
            if sel.startswith("tag:"):
                policy["tagOwners"][sel] = ["autogroup:admin"]
        if r["dst"] in env["hosts"]:
            policy["hosts"][r["dst"]] = f"{env['hosts'][r['dst']]['ip']}/32"
        if r["kind"] == "allow":
            entry = f"{r['dst']}:{','.join(map(str, r['ports']))}"
            by_src.setdefault(r["src"], [])
            if entry not in by_src[r["src"]]:
                by_src[r["src"]].append(entry)
    for src, dsts in by_src.items():
        policy["acls"].append({"action": "accept", "src": [src], "dst": dsts})
    policy["tagOwners"]["tag:router"] = ["autogroup:admin"]
    plan = []
    for net_ in env["networks"]:
        routes = minimal_routes(env, reqs, net_["id"])
        routers = [r for r, d in env2["routers"].items() if d["network"] == net_["id"]]
        if not routes or not routers:
            continue
        for c in routes:
            policy["autoApprovers"]["routes"][c] = ["tag:router"]
        for r in routers:
            env2["routers"][r]["advertise"], env2["routers"][r]["approved"] = list(routes), []
            plan.append({"router": r, "network": net_["id"], "cloud": net_["cloud"], "routes": routes,
                         "commands": ["sudo sysctl -w net.ipv4.ip_forward=1",
                                      f"sudo meshctl up --advertise-tags=tag:router --advertise-routes={','.join(routes)}",
                                      *CLOUD_PREREQ[net_["cloud"]]]})
    return policy, env2, plan


def patterns(env: dict, reqs: list[dict], plan: list[dict]) -> list[str]:
    out = ["group-grants", "tag-owned-servers"] if any(r["dst"].startswith("tag:") or r["src"].startswith("tag:") for r in reqs) else ["group-grants"]
    if plan:
        out += ["subnet-router-per-network", "least-privilege-routes", "autoapproved-routes"]
    if any(sum(1 for p in plan if p["network"] == n["id"]) > 1 for n in env["networks"]):
        out.append("ha-router-pair")
    if any(r["kind"] == "allow" and any(env["users"][u]["external"] for u in _members(env, r["src"])) for r in reqs
           if r["src"].startswith("group:")):
        out.append("external-scoped-to-host")
    if any(n["kind"] == "k8s" for n in env["nodes"]):
        out.append("k8s-operator-proxy")
    return out


def run_probes(policy: dict, env: dict, probes: list[dict]) -> list[dict]:
    rows = []
    for p in probes:
        if p.get("unresolved"):
            rows.append({**p, "pass": False, "verdict": "deny", "reason": f"no device matches {p['unresolved']}", "trace": [],
                         "acl_rule": None, "route_state": "n/a"})
            continue
        res = nm.evaluate(policy, env, p)
        good = res.verdict == "allow" if p["kind"] == "allow" else not res.acl_ok
        rows.append({**p, "pass": good, "verdict": res.verdict, "acl_rule": res.acl_rule, "route_state": res.route_state,
                     "trace": res.trace, "reason": "; ".join(res.trace)})
    return rows


def validate(policy: dict, env: dict, requirements: list[dict]) -> dict:
    rows = run_probes(policy, env, rq.probes(env, requirements))
    refs = nm.check_refs(policy)
    failing = [r["id"] for r in rows if not r["pass"]]
    return {"probes": rows, "refs": refs, "passed": len(rows) - len(failing), "total": len(rows), "failing": failing,
            "ready": not failing and not refs}


def risks(env: dict, requirements: list[dict], policy: dict | None) -> list[dict]:
    out = []
    note_ids = {n["id"] for n in env["notes"]}

    def add(rid, sev, title, detail, sources, owner="se"):
        out.append({"id": rid, "severity": sev, "title": title, "detail": detail, "sources": sources, "owner": owner, "status": "open"})

    for r in requirements:
        if r["kind"] == "allow" and r["src"].startswith("group:") and any(env["users"][u]["external"] for u in _members(env, r["src"])):
            add(f"R-EXTERNAL-{r['id']}", "medium", f"External group {r['src']} gets access to {r['dst']}",
                "Scope it to the single host and port, keep the explicit deny for everything else, and review it with the customer's security owner.",
                [f"req:{r['id']}"] + ([f"note:{r['note']}"] if r.get("note") in note_ids else []), "customer")
    for n in env["networks"]:
        routers = [x for x, d in env["routers"].items() if d["network"] == n["id"]]
        if len(routers) == 1 and any(h["network"] == n["id"] for h in env["hosts"].values()):
            add(f"R-SPOF-{n['id']}", "medium", f"One subnet router for {n['id']}",
                "A single router is a single point of failure for every host behind it. Add a second router advertising the same routes.",
                [f"network:{n['id']}", f"router:{routers[0]}"])
    nets = env["networks"]
    for i, a in enumerate(nets):
        for b in nets[i + 1:]:
            if nm.net(a["cidr"]).overlaps(nm.net(b["cidr"])):
                add(f"R-OVERLAP-{a['id']}-{b['id']}", "high", f"Address ranges of {a['id']} and {b['id']} overlap",
                    "Longest-prefix routing can send traffic to the wrong site. Advertise only the /24s that hold required hosts, or renumber one network.",
                    [f"network:{a['id']}", f"network:{b['id']}"], "customer")
    for rname, r in env["routers"].items():
        for c in r["advertise"]:
            if nm.net(c).prefixlen < 24:
                add(f"R-BROAD-ROUTE-{rname}", "medium", f"{rname} advertises the whole range {c}",
                    "Everything in the range becomes reachable through the router if a broad rule exists. Advertise only the subnets that hold required hosts.",
                    [f"router:{rname}"])
    for n in env["notes"]:
        if n.get("kind") == "question":
            add(f"R-OPEN-{n['id']}", "info", "Open question from the call", n["text"], [f"note:{n['id']}"], "customer")
    for i, rule in enumerate((policy or {}).get("acls", [])):
        if "*" in rule.get("src", []) or any(nm.split_dst(d)[0] == "*" for d in rule.get("dst", [])):
            add(f"R-WILDCARD-{i}", "high", f"Wildcard in access rule {i}",
                "A rule with `*` as source or destination reaches everything it can route to. Replace it with the specific grants.",
                [f"acl:{i}"], "customer")
    return out


def source_exists(src: str, env: dict, reqs: list[dict], policy: dict | None) -> bool:
    kind, _, key = src.partition(":")
    if kind == "note":
        return key in {n["id"] for n in env["notes"]}
    if kind == "req":
        return key in {r["id"] for r in reqs}
    if kind == "network":
        return key in {n["id"] for n in env["networks"]}
    if kind == "router":
        return key in env["routers"]
    if kind == "acl":
        return policy is not None and int(key) < len(policy.get("acls", []))
    return False


def impact(env: dict, requirements: list[dict], rows: list[dict]) -> list[dict]:
    out = []
    for r in requirements:
        if r["kind"] != "allow":
            continue
        mine = [p for p in rows if p["req"] == r["id"]]
        out.append({"req": r["id"], "who": r["src"], "devices": len(rq.src_nodes(env, r["src"])), "reaches": r["dst"], "ports": r["ports"],
                    "ok": bool(mine) and all(p["pass"] for p in mine)})
    return out


def policy_text(p: dict) -> str:
    return json.dumps(p, indent=2)
