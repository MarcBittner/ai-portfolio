"""Policy semantics: who may reach what, and whether a route exists to get there.

Modelled on a mesh access policy: default deny, ordered accept rules, tags, groups, host aliases,
subnet routers whose advertised routes must be approved, longest-prefix route selection.
"""

from __future__ import annotations

import ipaddress
import re
from dataclasses import dataclass, field

PORT_RE = re.compile(r"^(\*|\d{1,5}(-\d{1,5})?)(,(\d{1,5}(-\d{1,5})?))*$")


def net(text: str) -> ipaddress.IPv4Network:
    return ipaddress.ip_network(text, strict=False)  # type: ignore[return-value]


def split_dst(entry: str) -> tuple[str, str]:
    target, _, ports = entry.rpartition(":")
    return target, ports


def ports_match(spec: str, port: int) -> bool:
    if spec == "*":
        return True
    for part in spec.split(","):
        lo, _, hi = part.partition("-")
        if int(lo) <= port <= int(hi or lo):
            return True
    return False


def alias_net(policy: dict, name: str) -> ipaddress.IPv4Network | None:
    raw = policy.get("hosts", {}).get(name)
    if raw is None:
        try:
            return net(name)
        except ValueError:
            return None
    return net(raw)


def src_matches(policy: dict, entry: str, node: dict) -> bool:
    if entry == "*":
        return True
    if entry.startswith("group:"):
        return node.get("user") in policy.get("groups", {}).get(entry, [])
    if entry.startswith("tag:"):
        return entry in node.get("tags", [])
    if entry == "autogroup:member":
        return node.get("user") is not None
    if "@" in entry:
        return node.get("user") == entry
    n = alias_net(policy, entry)
    return n is not None and ipaddress.ip_address(node["ip"]) in n


def dst_matches(policy: dict, target: str, ip: str, node: dict | None) -> bool:
    if target == "*":
        return True
    if target.startswith("group:"):
        return node is not None and node.get("user") in policy.get("groups", {}).get(target, [])
    if target.startswith("tag:"):
        return node is not None and target in node.get("tags", [])
    if "@" in target:
        return node is not None and node.get("user") == target
    n = alias_net(policy, target)
    return n is not None and ipaddress.ip_address(ip) in n


def autoapproved(policy: dict, router: dict, node: dict, cidr: str) -> bool:
    owners = set(node.get("tags", []))
    for key, approvers in policy.get("autoApprovers", {}).get("routes", {}).items():
        if net(cidr).subnet_of(net(key)) and owners & set(approvers):  # type: ignore[arg-type]
            return True
    return False


def effective_routes(policy: dict, env: dict, router_name: str) -> list[str]:
    router = env["routers"][router_name]
    node = next(n for n in env["nodes"] if n["name"] == router_name)
    return [c for c in router["advertise"] if c in router.get("approved", []) or autoapproved(policy, router, node, c)]


def check_refs(policy: dict) -> list[dict]:
    errors: list[dict] = []
    owners = set(policy.get("tagOwners", {}))
    groups = set(policy.get("groups", {}))
    hosts = set(policy.get("hosts", {}))

    def need(ref: str, where: str) -> None:
        if ref.startswith("tag:") and ref not in owners:
            errors.append({"ref": ref, "kind": "tag", "where": where})
        elif ref.startswith("group:") and ref not in groups:
            errors.append({"ref": ref, "kind": "group", "where": where})
        elif not ref.startswith(("tag:", "group:", "autogroup:")) and ref != "*" and "@" not in ref and ref not in hosts:
            try:
                net(ref)
            except ValueError:
                errors.append({"ref": ref, "kind": "host", "where": where})

    for i, rule in enumerate(policy.get("acls", [])):
        for s in rule.get("src", []):
            need(s, f"acl:{i}")
        for d in rule.get("dst", []):
            target, ports = split_dst(d)
            need(target, f"acl:{i}")
            if not PORT_RE.match(ports):
                errors.append({"ref": d, "kind": "ports", "where": f"acl:{i}"})
    for cidr, approvers in policy.get("autoApprovers", {}).get("routes", {}).items():
        for a in approvers:
            need(a, f"autoApprovers:{cidr}")
    return errors


@dataclass
class Result:
    verdict: str
    acl_ok: bool
    acl_rule: int | None
    near_port: tuple[int, int] | None
    route_state: str
    routers: list[str] = field(default_factory=list)
    unapproved: list[tuple[str, str]] = field(default_factory=list)
    trace: list[str] = field(default_factory=list)

    def as_dict(self) -> dict:
        return {"verdict": self.verdict, "acl_ok": self.acl_ok, "acl_rule": self.acl_rule, "route_state": self.route_state,
                "routers": self.routers, "trace": self.trace}


def acl_decision(policy: dict, src: dict, ip: str, dst_node: dict | None, port: int):
    near = None
    for i, rule in enumerate(policy.get("acls", [])):
        if rule.get("action") != "accept" or not any(src_matches(policy, s, src) for s in rule.get("src", [])):
            continue
        for j, d in enumerate(rule.get("dst", [])):
            target, ports = split_dst(d)
            if not dst_matches(policy, target, ip, dst_node):
                continue
            if ports_match(ports, port):
                return i, None
            near = near or (i, j)
    return None, near


def route_layer(policy: dict, env: dict, ip: str, network: str | None):
    addr = ipaddress.ip_address(ip)
    cands = [(net(c).prefixlen, r, env["routers"][r]["network"])
             for r in env["routers"] for c in effective_routes(policy, env, r) if addr in net(c)]
    unapproved = []
    for rname, r in env["routers"].items():
        eff = set(effective_routes(policy, env, rname))
        unapproved += [(rname, c) for c in r["advertise"] if c not in eff and addr in net(c) and r["network"] == network]
    if not cands:
        return ("unapproved" if unapproved else "unadvertised"), [], unapproved
    top = max(c[0] for c in cands)
    winners = [c for c in cands if c[0] == top]
    networks = {c[2] for c in winners}
    routers = sorted({c[1] for c in winners})
    if len(networks) > 1:
        return "ambiguous", routers, unapproved
    if network and networks != {network}:
        return "misrouted", routers, unapproved
    return "ok", routers, unapproved


def evaluate(policy: dict, env: dict, probe: dict) -> Result:
    src = next(n for n in env["nodes"] if n["name"] == probe["src"])
    dst_node = next((n for n in env["nodes"] if n["name"] == probe.get("dst_node")), None)
    ip, port = probe["dst_ip"], probe["port"]
    rule, near = acl_decision(policy, src, ip, dst_node, port)
    trace = []
    if rule is None:
        trace.append(f"{src['name']} -> {probe['dst_label']}:{port}: no accept rule matches (default deny)")
        if near:
            trace.append(f"rule {near[0]} matches source and destination but not port {port}")
    else:
        trace.append(f"rule {rule} accepts {src['name']} -> {probe['dst_label']}:{port}")
    if dst_node is not None:
        state, routers, unapproved = "n/a", [], []
    else:
        state, routers, unapproved = route_layer(policy, env, ip, probe.get("network"))
        trace.append(f"route to {ip}: {state}" + (f" via {', '.join(routers)}" if routers else ""))
    ok = rule is not None and state in ("ok", "n/a")
    return Result("allow" if ok else "deny", rule is not None, rule, near, state, routers, unapproved, trace)
