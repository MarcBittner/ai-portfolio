"""Parser for iptables-save, ip route and sysctl text, and a packet-path simulator.

A packet takes the netfilter path of a forwarding node: nat PREROUTING, routing, filter
INPUT or FORWARD, nat POSTROUTING. The first packet of a flow is conntrack state NEW.
"""

from __future__ import annotations

import ipaddress
import shlex
from dataclasses import dataclass, field

BUILTIN = {"filter": ("INPUT", "FORWARD", "OUTPUT"), "nat": ("PREROUTING", "INPUT", "OUTPUT", "POSTROUTING")}
KNOWN_TARGETS = {"ACCEPT", "DROP", "REJECT", "RETURN", "DNAT", "SNAT", "MASQUERADE", "LOG"}
PRIVATE = [ipaddress.ip_network(n) for n in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")]
MAX_CHAIN_DEPTH = 8


class ConfigError(ValueError):
    pass


@dataclass
class Rule:
    line: int
    text: str
    table: str
    chain: str
    src: tuple[ipaddress.IPv4Network, bool] | None = None
    dst: tuple[ipaddress.IPv4Network, bool] | None = None
    proto: str | None = None
    dport: tuple[int, int] | None = None
    iif: tuple[str, bool] | None = None
    oif: tuple[str, bool] | None = None
    ctstate: set[str] | None = None
    target: str = ""
    to_dest: tuple[ipaddress.IPv4Address, int | None] | None = None
    comment: str = ""

    @property
    def label(self) -> str:
        return self.comment or self.text


@dataclass
class Chain:
    name: str
    policy: str | None
    rules: list[Rule] = field(default_factory=list)
    line: int = 0


@dataclass
class Route:
    line: int
    text: str
    prefix: ipaddress.IPv4Network
    kind: str
    via: str | None = None
    dev: str | None = None


@dataclass
class Config:
    lines: list[str]
    meta: dict[str, str]
    routes: list[Route]
    sysctl: dict[str, tuple[int, int]]
    tables: dict[str, dict[str, Chain]]

    @property
    def node_ips(self) -> list[ipaddress.IPv4Address]:
        return [ipaddress.ip_address(x) for x in self.meta.get("ips", "").split(",") if x]

    @property
    def mem_mb(self) -> int:
        return int(self.meta.get("mem_mb", "0"))

    @property
    def uplink(self) -> str:
        return self.meta.get("uplink", "eth0")

    def rules(self, table: str | None = None):
        for tname, chains in self.tables.items():
            if table and tname != table:
                continue
            for chain in chains.values():
                yield from chain.rules

    def rule_at(self, line: int) -> Rule | None:
        return next((r for r in self.rules() if r.line == line), None)

    def chain_at(self, line: int) -> Chain | None:
        return next((c for t in self.tables.values() for c in t.values() if c.line == line), None)

    def route_at(self, line: int) -> Route | None:
        return next((r for r in self.routes if r.line == line), None)

    def text_at(self, line: int) -> str:
        return self.lines[line - 1] if 1 <= line <= len(self.lines) else ""


def _net(text: str) -> ipaddress.IPv4Network:
    try:
        return ipaddress.ip_network(text, strict=False)
    except ValueError as exc:
        raise ConfigError(f"bad address {text!r}") from exc


def _parse_rule(line: int, text: str, table: str) -> Rule:
    try:
        tok = shlex.split(text)
    except ValueError as exc:
        raise ConfigError(f"line {line}: {exc}") from exc
    if len(tok) < 2 or tok[0] != "-A":
        raise ConfigError(f"line {line}: expected '-A CHAIN ...'")
    rule = Rule(line, text, table, tok[1])
    neg = False
    i = 2
    while i < len(tok):
        t = tok[i]
        if t == "!":
            neg = True
            i += 1
            continue
        arg = tok[i + 1] if i + 1 < len(tok) else ""
        if t in ("-s", "--source"):
            rule.src = (_net(arg), neg)
        elif t in ("-d", "--destination"):
            rule.dst = (_net(arg), neg)
        elif t in ("-p", "--protocol"):
            rule.proto = arg.lower()
        elif t in ("--dport", "--destination-port"):
            lo, _, hi = arg.partition(":")
            try:
                rule.dport = (int(lo), int(hi or lo))
            except ValueError as exc:
                raise ConfigError(f"line {line}: bad port {arg!r}") from exc
        elif t in ("-i", "--in-interface"):
            rule.iif = (arg, neg)
        elif t in ("-o", "--out-interface"):
            rule.oif = (arg, neg)
        elif t == "--ctstate":
            rule.ctstate = set(arg.upper().split(","))
        elif t == "--comment":
            rule.comment = arg
        elif t == "-j":
            rule.target = arg
        elif t == "--to-destination":
            host, _, port = arg.partition(":")
            try:
                rule.to_dest = (ipaddress.ip_address(host), int(port) if port else None)
            except ValueError as exc:
                raise ConfigError(f"line {line}: bad --to-destination {arg!r}") from exc
        elif t in ("-m", "--match"):
            pass
        else:
            i += 1
            neg = False
            continue
        neg = False
        i += 2
    if not rule.target:
        raise ConfigError(f"line {line}: rule has no -j target")
    return rule


def _parse_route(line: int, text: str) -> Route:
    tok = text.split()
    if not tok:
        raise ConfigError(f"line {line}: empty route")
    kind = "dev"
    if tok[0] in ("blackhole", "unreachable", "prohibit"):
        kind, tok = "blackhole", tok[1:]
    if not tok:
        raise ConfigError(f"line {line}: route has no prefix")
    prefix = _net("0.0.0.0/0" if tok[0] == "default" else tok[0])
    opts = dict(zip(tok[1::2], tok[2::2], strict=False))
    return Route(line, text, prefix, kind, opts.get("via"), opts.get("dev"))


def parse(text: str) -> Config:
    lines = text.splitlines()
    cfg = Config(lines, {}, [], {}, {})
    section = ""
    table = ""
    for n, raw in enumerate(lines, 1):
        s = raw.strip()
        if not s:
            continue
        if s.startswith("### "):
            section, table = s[4:].strip(), ""
            continue
        if section == "node":
            for kv in s.split():
                k, _, v = kv.partition("=")
                cfg.meta[k] = v
        elif section == "ip route":
            cfg.routes.append(_parse_route(n, s))
        elif section == "sysctl":
            k, _, v = s.partition("=")
            try:
                cfg.sysctl[k.strip()] = (int(v.strip()), n)
            except ValueError as exc:
                raise ConfigError(f"line {n}: sysctl value must be an integer") from exc
        elif section == "iptables-save":
            if s.startswith("*"):
                table = s[1:]
                if table not in BUILTIN:
                    raise ConfigError(f"line {n}: unsupported table {table!r} (filter and nat only)")
                cfg.tables[table] = {c: Chain(c, "ACCEPT") for c in BUILTIN[table]}
            elif s.startswith(":"):
                name, policy = s[1:].split()[:2]
                cfg.tables[table][name] = Chain(name, None if policy == "-" else policy, [], n)
            elif s == "COMMIT":
                table = ""
            elif s.startswith("-A"):
                if not table:
                    raise ConfigError(f"line {n}: rule outside a table")
                rule = _parse_rule(n, s, table)
                if rule.chain not in cfg.tables[table]:
                    raise ConfigError(f"line {n}: chain {rule.chain} is not declared")
                cfg.tables[table][rule.chain].rules.append(rule)
            elif not s.startswith("#"):
                raise ConfigError(f"line {n}: cannot read {s[:40]!r}")
        else:
            raise ConfigError(f"line {n}: text before the first '### section' header")
    for rule in cfg.rules():
        if rule.target not in KNOWN_TARGETS and rule.target not in cfg.tables[rule.table]:
            raise ConfigError(f"line {rule.line}: jump to undeclared chain {rule.target}")
    if not cfg.routes or "ips" not in cfg.meta:
        raise ConfigError("config needs a '### node' header with ips= and an '### ip route' section")
    return cfg


@dataclass
class Packet:
    src: ipaddress.IPv4Address
    dst: ipaddress.IPv4Address
    proto: str
    dport: int
    iif: str
    oif: str | None = None


def _net_match(spec, addr) -> bool:
    if spec is None:
        return True
    net, neg = spec
    return (addr in net) != neg


def _name_match(spec, name) -> bool:
    if spec is None:
        return True
    want, neg = spec
    return (name == want) != neg


def matches(rule: Rule, p: Packet) -> bool:
    if rule.proto not in (None, "all") and rule.proto != p.proto:
        return False
    if rule.dport and not rule.dport[0] <= p.dport <= rule.dport[1]:
        return False
    if rule.ctstate is not None and "NEW" not in rule.ctstate:
        return False
    return (_net_match(rule.src, p.src) and _net_match(rule.dst, p.dst)
            and _name_match(rule.iif, p.iif) and _name_match(rule.oif, p.oif or ""))


@dataclass
class Step:
    table: str
    chain: str
    line: int | None
    text: str
    action: str

    def as_dict(self) -> dict:
        return {"table": self.table, "chain": self.chain, "line": self.line, "text": self.text, "action": self.action}


@dataclass
class Trace:
    verdict: str
    steps: list[Step]
    dst_after: str
    dport_after: int
    oif: str | None = None
    route_line: int | None = None
    decided_line: int | None = None
    decided_hook: str = ""
    snat: bool = False
    snat_line: int | None = None
    need_snat: bool = False
    reason: str = ""

    @property
    def delivered(self) -> bool:
        return self.verdict == "ACCEPT"

    def as_dict(self) -> dict:
        return {"verdict": self.verdict, "delivered": self.delivered, "steps": [s.as_dict() for s in self.steps],
                "dst_after": self.dst_after, "dport_after": self.dport_after, "oif": self.oif,
                "route_line": self.route_line, "decided_line": self.decided_line, "decided_hook": self.decided_hook,
                "snat": self.snat, "need_snat": self.need_snat, "reason": self.reason}


def _walk(cfg: Config, table: str, chain_name: str, p: Packet, steps: list[Step], depth: int = 0):
    """Returns (verdict, line) for a terminal rule, or (None, None) when the chain falls through."""
    if depth > MAX_CHAIN_DEPTH:
        raise ConfigError("chain jumps nest too deep (loop?)")
    for rule in cfg.tables[table][chain_name].rules:
        if not matches(rule, p):
            continue
        tgt = rule.target
        steps.append(Step(table, chain_name, rule.line, rule.label, tgt))
        if tgt in ("ACCEPT", "DROP", "REJECT"):
            return tgt, rule.line
        if tgt == "RETURN":
            return None, None
        if tgt == "DNAT" and rule.to_dest:
            p.dst = rule.to_dest[0]
            if rule.to_dest[1]:
                p.dport = rule.to_dest[1]
            return "ACCEPT", rule.line
        if tgt in ("SNAT", "MASQUERADE"):
            return "ACCEPT", rule.line
        if tgt in cfg.tables[table]:
            verdict, line = _walk(cfg, table, tgt, p, steps, depth + 1)
            if verdict:
                return verdict, line
    return None, None


def _hook(cfg: Config, table: str, chain: str, p: Packet, steps: list[Step]):
    verdict, line = _walk(cfg, table, chain, p, steps)
    if verdict:
        return verdict, line
    policy = cfg.tables[table][chain].policy or "ACCEPT"
    steps.append(Step(table, chain, None, f"chain policy {policy}", policy))
    return policy, None


def lookup(cfg: Config, dst: ipaddress.IPv4Address) -> Route | None:
    best = None
    for r in cfg.routes:
        if dst in r.prefix and (best is None or r.prefix.prefixlen > best.prefix.prefixlen):
            best = r
    return best


def simulate(cfg: Config, src: str, dst: str, proto: str, dport: int, iif: str) -> Trace:
    try:
        p = Packet(ipaddress.ip_address(src), ipaddress.ip_address(dst), proto.lower(), int(dport), iif)
    except ValueError as exc:
        raise ConfigError(f"bad packet: {exc}") from exc
    if not 0 < p.dport < 65536:
        raise ConfigError("port must be 1-65535")
    steps: list[Step] = []
    original_src = p.src
    if "nat" in cfg.tables:
        _hook(cfg, "nat", "PREROUTING", p, steps)
    trace = Trace("DROP", steps, str(p.dst), p.dport)
    local = p.dst in cfg.node_ips
    route = None
    if not local:
        route = lookup(cfg, p.dst)
        if route is None:
            trace.verdict, trace.reason = "NO_ROUTE", f"no route to {p.dst}"
            return trace
        trace.route_line = route.line
        if route.kind == "blackhole":
            trace.verdict, trace.decided_line = "BLACKHOLE", route.line
            trace.reason = f"route '{route.text}' discards traffic to {p.dst}"
            return trace
        p.oif = route.dev
        trace.oif = route.dev
    chain = "INPUT" if local else "FORWARD"
    verdict, line = _hook(cfg, "filter", chain, p, steps)
    trace.verdict, trace.decided_line, trace.decided_hook = verdict, line, f"filter/{chain}"
    trace.dst_after, trace.dport_after = str(p.dst), p.dport
    if verdict != "ACCEPT":
        trace.reason = (f"rule on line {line} {verdict.lower()}s it" if line
                        else f"no rule accepts it, so the {chain} policy {verdict} applies")
        return trace
    if not local and "nat" in cfg.tables:
        sp = Packet(original_src, p.dst, p.proto, p.dport, iif, p.oif)
        post: list[Step] = []
        v, ln = _walk(cfg, "nat", "POSTROUTING", sp, post)
        steps.extend(post)
        rule = cfg.rule_at(ln) if ln else None
        trace.snat = bool(rule and rule.target in ("SNAT", "MASQUERADE"))
        trace.snat_line = ln if trace.snat else None
    trace.need_snat = (not local and p.oif == cfg.uplink and any(original_src in n for n in PRIVATE)
                       and not any(p.dst in n for n in PRIVATE))
    trace.reason = "delivered" + (", source rewritten (SNAT)" if trace.snat else "")
    return trace


def representative(rule: Rule) -> Packet | None:
    """A packet that this rule is written to match, or None if one cannot be built."""
    if rule.src and rule.src[1] or rule.dst and rule.dst[1] or rule.ctstate is not None:
        return None
    src = next(rule.src[0].hosts(), rule.src[0].network_address) if rule.src else ipaddress.ip_address("10.244.1.1")
    dst = next(rule.dst[0].hosts(), rule.dst[0].network_address) if rule.dst else ipaddress.ip_address("10.244.2.1")
    return Packet(src, dst, rule.proto if rule.proto not in (None, "all") else "tcp",
                  rule.dport[0] if rule.dport else 1,
                  rule.iif[0] if rule.iif and not rule.iif[1] else "cni0",
                  rule.oif[0] if rule.oif and not rule.oif[1] else "cni0")


def entry_chains(cfg: Config, table: str, chain: str) -> list[str]:
    """Builtin chains from which `chain` can be reached."""
    if chain in BUILTIN[table]:
        return [chain]
    out = []
    for c in cfg.tables[table].values():
        if any(r.target == chain for r in c.rules):
            out += entry_chains(cfg, table, c.name)
    return sorted(set(out))


def shadowed(cfg: Config) -> list[tuple[Rule, Rule]]:
    """(dropping rule, rule that decides its own traffic first) for filter DROP/REJECT rules that never fire."""
    out = []
    for rule in cfg.rules("filter"):
        if rule.target not in ("DROP", "REJECT"):
            continue
        pkt = representative(rule)
        if pkt is None:
            continue
        for entry in entry_chains(cfg, "filter", rule.chain):
            steps: list[Step] = []
            verdict, line = _walk(cfg, "filter", entry, pkt, steps)
            if verdict == "ACCEPT" and line and line != rule.line:
                out.append((rule, cfg.rule_at(line)))
                break
    return out
