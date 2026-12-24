"""Who can reach whom: security groups, NetworkPolicy and VPC endpoints evaluated on the parsed files.

Every answer is True, False or None. None means the files do not settle it.
"""

import ipaddress
from dataclasses import dataclass, field

from .parse import Terraform

ANYWHERE = "0.0.0.0/0"


def network(value):
    try:
        return ipaddress.ip_network(value, strict=False)
    except (ValueError, TypeError):
        return None


def covers(blocks, dest, excepts=()):
    """True when the union of `blocks` minus `excepts` holds every address of `dest`."""
    dest = network(dest)
    if dest is None:
        return False
    if any(e.version == dest.version and e.overlaps(dest) for e in map(network, excepts) if e):
        return False
    left = [dest]
    for b in filter(None, map(network, blocks)):
        if b.version != dest.version:
            continue
        rest = []
        for part in left:
            if part.subnet_of(b):
                continue
            rest += part.address_exclude(b) if b.subnet_of(part) else [part]
        left = rest
    return not left


def _number(v, default):
    try:
        return int(v)
    except (TypeError, ValueError):
        return default


@dataclass
class Rule:
    proto: str
    low: int
    high: int
    line: int
    cidrs: list = field(default_factory=list)
    groups: list = field(default_factory=list)
    prefixes: list = field(default_factory=list)
    unresolved: list = field(default_factory=list)

    def hits(self, port, proto="tcp"):
        return self.proto in ("-1", "all") or (self.proto == proto and self.low <= port <= self.high)

    def label(self):
        ports = "all ports" if self.proto in ("-1", "all") else (
            f"{self.proto} {self.low}" + (f"-{self.high}" if self.high != self.low else ""))
        peers = self.cidrs + [f"group {g}" for g in self.groups] + ["a prefix list" for _ in self.prefixes]
        return f"{ports} {', '.join(map(str, peers + self.unresolved))}"


def _rule(tf: Terraform, b, line, own, proto, cidrs, groups, prefixes):
    r = Rule(str(proto).lower(), _number(tf.value(b.get("from_port")), 0), _number(tf.value(b.get("to_port")), 65535), line)
    if tf.value(b.get("self")) is True:
        r.groups.append(own)
    for key in cidrs:
        for c in tf.values(b.get(key)):
            (r.cidrs if network(c) else r.unresolved).append(c)
    for key in groups:
        raw = b.get(key)
        for g in raw if isinstance(raw, list) else [raw]:
            if g is None:
                continue
            target, _ = tf.ref(g)
            if target is not None and target.type == "aws_security_group":
                r.groups.append(target.name)
            else:
                r.unresolved.append(g)
    for key in prefixes:
        raw = b.get(key)
        for p in raw if isinstance(raw, list) else [raw]:
            if p is not None:
                target, _ = tf.ref(p)
                r.prefixes.append(target.name if target is not None else p)
    return r


def sg_rules(tf: Terraform, name, direction):
    sg = tf.get("aws_security_group", name)
    out = []
    if sg is None:
        return out
    inline = sg.get(direction) or []
    for b in inline if isinstance(inline, list) else [inline]:
        if isinstance(b, dict):
            out.append(_rule(tf, b, b.get("__start_line__", sg.line), name, tf.value(b.get("protocol")),
                             ["cidr_blocks"], ["security_groups"], ["prefix_list_ids"]))

    def mine(b):
        target, _ = tf.ref(b.get("security_group_id"))
        return target is sg

    for b in tf.all("aws_security_group_rule"):
        if mine(b) and tf.value(b.get("type")) == direction:
            out.append(_rule(tf, b, b.line, name, tf.value(b.get("protocol")),
                             ["cidr_blocks"], ["source_security_group_id"], ["prefix_list_ids"]))
    for b in tf.all(f"aws_vpc_security_group_{direction}_rule"):
        if mine(b):
            out.append(_rule(tf, b, b.line, name, tf.value(b.get("ip_protocol")),
                             ["cidr_ipv4"], ["referenced_security_group_id"], ["prefix_list_id"]))
    return out


def sg_allows(tf, sgs, direction, port, proto="tcp", cidrs=(), groups=(), prefix=None):
    """(verdict, line). Rules of all attached groups add up, as they do in a VPC."""
    maybe = None
    for name in sgs:
        for r in sg_rules(tf, name, direction):
            if not r.hits(port, proto):
                continue
            if set(r.groups) & set(groups) or (prefix and prefix in r.prefixes) or ANYWHERE in r.cidrs:
                return True, r.line
            if cidrs and all(covers(r.cidrs, c) for c in cidrs):
                return True, r.line
            if r.unresolved:
                maybe = r.line
    return (None, maybe) if maybe else (False, None)


def subnet_cidrs(tf, raw):
    out = []
    for s in raw if isinstance(raw, list) else []:
        target, _ = tf.ref(s)
        c = tf.value(target.get("cidr_block")) if target is not None else None
        if network(c):
            out.append(c)
    return out


def group_names(tf, raw):
    """Names of the referenced security groups, or None when one cannot be found in the file."""
    if not isinstance(raw, list) or not raw:
        return None
    found = [tf.ref(g)[0] for g in raw]
    if any(f is None or f.type != "aws_security_group" for f in found):
        return None
    return [f.name for f in found]


# NetworkPolicy ---------------------------------------------------------------------------------

KUBE_DNS = {"ns": {"kubernetes.io/metadata.name": "kube-system"}, "pod": {"k8s-app": "kube-dns"}}


def selects(selector, labels):
    if not isinstance(selector, dict):
        return False
    for k, v in (selector.get("matchLabels") or {}).items():
        if labels.get(k) != v:
            return False
    for e in selector.get("matchExpressions") or []:
        key, op, vals = e.get("key"), e.get("operator"), e.get("values") or []
        ok = {"In": labels.get(key) in vals, "NotIn": labels.get(key) not in vals,
              "Exists": key in labels, "DoesNotExist": key not in labels}.get(op, False)
        if not ok:
            return False
    return True


def policy_types(spec):
    return spec.get("policyTypes") or (["Ingress", "Egress"] if "egress" in spec else ["Ingress"])


class Policies:
    """The NetworkPolicies that select one pod. Kubernetes adds them up; the first one isolates."""

    def __init__(self, docs, namespace, labels):
        self.items = [
            d for d in docs
            if d.get("kind") == "NetworkPolicy" and isinstance(d.get("spec"), dict)
            and (d.get("metadata") or {}).get("namespace", "default") == namespace
            and selects(d["spec"].get("podSelector") or {}, labels)
        ]

    def isolates(self, direction):
        return [p for p in self.items if direction in policy_types(p["spec"])]

    def rules(self, direction):
        """(policy, rule, peers, line) for each rule; peers None means everyone."""
        key = "from" if direction == "Ingress" else "to"
        for p in self.isolates(direction):
            for r in p["spec"].get(direction.lower()) or []:
                yield p, r, r.get(key) or None, getattr(r, "line", p.line)

    @staticmethod
    def port_hit(rule, port, proto="tcp"):
        ports = rule.get("ports")
        if not ports:
            return True
        for p in ports:
            if str(p.get("protocol", "TCP")).lower() != proto:
                continue
            if "port" not in p:
                return True
            low = _number(p["port"], None)
            if low is not None and low <= port <= _number(p.get("endPort"), low):
                return True
        return False

    def allows_cidrs(self, direction, cidrs, port, proto="tcp"):
        """(verdict, line). No policy for this direction means allowed."""
        chosen = self.isolates(direction)
        if not chosen:
            return True, None
        blocks, line = [], None
        for _, r, peers, at in self.rules(direction):
            if not self.port_hit(r, port, proto):
                continue
            if peers is None:
                return True, at
            for peer in peers:
                b = peer.get("ipBlock")
                if b and network(b.get("cidr")):
                    line = line or at
                    if all(covers([b["cidr"]], c, b.get("except") or ()) for c in cidrs):
                        return True, at
                    if not b.get("except"):
                        blocks.append(b["cidr"])
        if cidrs and all(covers(blocks, c) for c in cidrs):
            return True, line
        return False, chosen[0].line

    def allows_prefix_list(self, port, inside):
        """A NetworkPolicy cannot name a prefix list, so ranges outside the VPC can only be 'maybe'."""
        chosen = self.isolates("Egress")
        if not chosen:
            return True, None
        maybe = None
        for _, r, peers, at in self.rules("Egress"):
            if not self.port_hit(r, port):
                continue
            if peers is None:
                return True, at
            for peer in peers:
                cidr = (peer.get("ipBlock") or {}).get("cidr")
                if cidr == ANYWHERE:
                    return True, at
                if network(cidr) and not covers(inside, cidr):
                    maybe = at
        return (None, maybe) if maybe else (False, chosen[0].line)

    def allows_dns(self, pod_cidrs):
        chosen = self.isolates("Egress")
        if not chosen:
            return True, None
        for _, r, peers, at in self.rules("Egress"):
            if not self.port_hit(r, 53, "udp"):
                continue
            if peers is None or any(is_dns_peer(p) for p in peers):
                return True, at
            for p in peers:
                b = p.get("ipBlock") or {}
                if pod_cidrs and all(covers([b.get("cidr")], c, b.get("except") or ()) for c in pod_cidrs):
                    return True, at
        return False, chosen[0].line


def is_dns_peer(peer):
    ns = peer.get("namespaceSelector")
    if ns is None or "ipBlock" in peer:
        return False
    return selects(ns or {}, KUBE_DNS["ns"]) and ("podSelector" not in peer or selects(peer["podSelector"] or {}, KUBE_DNS["pod"]))
