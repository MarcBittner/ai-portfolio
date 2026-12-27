"""Holds a set of input rules against the needs: what the rules stop, and what they let in that nobody asked for."""
from .cluster import Inventory
from .faults import Bad
from .needs import Need, sources, targets
from .nft import Box, End, Ruleset, everything, follow
from .spans import Spans, both, minus, say_addresses, say_ports, size, spans

UNKNOWN = "eth-unknown"


def _interface(inv: Inventory, rules: Ruleset) -> str:
    if rules.interfaces and not inv.interface:
        name, line = next(iter(rules.interfaces.items()))
        raise Bad(line, f'This rule names the interface "{name}". Say in the inventory where cluster traffic arrives: '
                        "[all:vars] and below it cluster_interface=<name>.")
    return inv.interface or UNKNOWN


def _kinds_of_host(inv: Inventory, rules: Ruleset, hosts: list[str]) -> list[str]:
    """Hosts differ only where a rule names a destination address, so one host stands for all that meet the same ones."""
    named = [t.want for _, chains in rules.base() for c in chains.values() for r in c.rules for t in r.tests if t.kind == "daddr"]
    first: dict[tuple, str] = {}
    for h in hosts:
        ip = inv.hosts[h]
        first.setdefault(tuple(bool(both(((ip, ip),), w)) for w in named), h)
    return list(first.values())


def stopped(inv: Inventory, rules: Ruleset, need: Need) -> tuple[list[End], Spans, int]:
    """The dropped parts, the ports that are open from every source, and the line that lets most of it in."""
    face = _interface(inv, rules)
    src = sources(inv, need)
    lost: list[End] = []
    closed: Spans = ()
    line = 0
    for host in _kinds_of_host(inv, rules, targets(inv, need)):
        ip = inv.hosts[host]
        ends = follow(rules, ip, Box(src, need.ports, need.proto, face))
        if both(src, ((ip, ip),)):
            ends += follow(rules, ip, Box(((ip, ip),), need.ports, need.proto, "lo"))
        for e in ends:
            if e.accepted:
                line = line or e.line
            else:
                lost.append(e)
                closed = spans((*closed, *e.box.ports))
    return lost, minus(need.ports, closed), line


def judge(inv: Inventory, files: dict[str, Ruleset], need: Need) -> dict:
    rules = files[need.to]
    lost, open_ports, line = stopped(inv, rules, need)
    by_line: dict[int, dict] = {}
    for e in lost:
        s = by_line.setdefault(e.line, {"line": e.line, "ports": (), "sources": (), "path": set()})
        s["ports"], s["sources"] = spans((*s["ports"], *e.box.ports)), spans((*s["sources"], *e.box.src))
        s["path"] |= set(e.path)
    total, free = size(need.ports), size(open_ports)
    return {
        "id": need.id, "from": need.source, "to": need.to, "only": need.only, "proto": need.proto, "ports": say_ports(need.ports),
        "why": need.why, "breaks": need.breaks, "asks": need.asks, "picks": need.picks, "total": total, "open": free,
        "state": "open" if not lost else "part" if free else "closed", "line": line,
        "stops": [{"line": s["line"], "text": rules.lines[s["line"] - 1].strip(), "ports": say_ports(s["ports"]),
                   "sources": say_addresses(s["sources"]), "path": sorted(s["path"])} for s in by_line.values()],
    }


def _less(boxes: list[tuple[Spans, Spans]], src: Spans, ports: Spans) -> list[tuple[Spans, Spans]]:
    out = []
    for s, p in boxes:
        inside = both(s, src)
        rest = minus(p, ports)
        out += [x for x in ((minus(s, src), p), (inside, rest)) if x[0] and x[1]]
    return out


def doors(inv: Inventory, files: dict[str, Ruleset], needs: list[Need]) -> list[dict]:
    """What each accepting line lets in beyond the needs. Addresses of this cluster's own hosts are told apart from the rest."""
    own = inv.addresses(inv.hosts)
    out = []
    for role, rules in files.items():
        found: dict[int, dict] = {}
        face = _interface(inv, rules)
        for host in _kinds_of_host(inv, rules, inv.groups[role]):
            mine = [n for n in needs if n.to == role and host in targets(inv, n)]
            for proto in ("tcp", "udp"):
                for e in follow(rules, inv.hosts[host], everything(proto, face)):
                    left = [(e.box.src, e.box.ports)] if e.accepted else []
                    for n in mine:
                        if n.proto == proto:
                            left = _less(left, sources(inv, n), n.ports)
                    for src, ports in left:
                        d = found.setdefault(e.line, {"src": (), "ports": (), "protos": set()})
                        d["src"], d["ports"] = spans((*d["src"], *src)), spans((*d["ports"], *ports))
                        d["protos"].add(proto)
        for line, d in sorted(found.items()):
            strangers = minus(d["src"], own)
            out.append({"role": role, "line": line, "text": rules.lines[line - 1].strip(), "ports": say_ports(d["ports"]),
                        "protos": " and ".join(sorted(d["protos"])), "strangers": size(strangers), "own": size(both(d["src"], own)),
                        "anywhere": size(d["src"]) > 2**31})
    return sorted(out, key=lambda d: (not d["anywhere"], -d["strangers"], d["role"], d["line"]))
