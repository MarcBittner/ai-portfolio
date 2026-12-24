"""Reader for Junos, both `| display set` and the curly-brace form."""

from __future__ import annotations

import re
from ipaddress import IPv4Address, IPv4Interface, IPv4Network

from .model import Acl, BgpGroup, Device, Iface, InputError, Rule, Static, Term, Vrrp

HARMLESS_TOP = {"version", "system", "snmp", "chassis", "event-options", "services", "class-of-service", "groups"}
HARMLESS_PROTOCOLS = {"lldp", "lldp-med", "lacp", "router-advertisement", "igmp-snooping"}
PORTS = {"http": 80, "https": 443, "ssh": 22, "bgp": 179, "domain": 53, "snmp": 161, "telnet": 23}


def tokens(text: str) -> list[str]:
    return [t.strip('"') for t in re.findall(r'"[^"]*"|\[|\]|[^\s\[\];]+', text)]


def curly_to_set(text: str, file: str) -> list[tuple[int, str]]:
    """Flatten the brace form into (line number, set command)."""
    out: list[tuple[int, str]] = []
    stack: list[tuple[str, bool]] = []
    comment = False
    for no, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if comment or line.startswith("/*"):
            comment = "*/" not in line
            continue
        line = re.sub(r"\s*##.*$", "", line)
        if not line or line.startswith("#"):
            continue
        inactive = line.startswith("inactive:")
        line = line.removeprefix("inactive:").strip()
        for part in re.findall(r"[^{};]+[{;]|\}", line):
            part = part.strip()
            if part == "}":
                if not stack:
                    raise InputError(f"{file} line {no}: a closing brace too many")
                stack.pop()
            elif part.endswith("{"):
                stack.append((part[:-1].strip(), inactive))
                if inactive:
                    out.append((no, "deactivate " + " ".join(s for s, _ in stack)))
            else:
                path = " ".join([s for s, _ in stack] + [part[:-1].strip()])
                out.append((no, "set " + path))
                if inactive:
                    out.append((no, "deactivate " + path))
    if stack:
        raise InputError(f"{file}: '{stack[-1][0]} {{' is never closed")
    return out


def is_curly(text: str) -> bool:
    return bool(re.search(r"^\s*(interfaces|system|protocols|routing-options|policy-options)\s*\{", text, re.MULTILINE))


def _values(words: list[str]) -> list[str]:
    return [w for w in words if w not in ("[", "]")]


def _prefix(p: str) -> IPv4Network:
    return IPv4Network(p if "/" in p else p + "/32", strict=False)


def parse(name: str, file: str, text: str) -> Device:
    lines = text.splitlines()
    d = Device(name=name, vendor="junos", file=file, lines=lines)
    if is_curly(text):
        commands = curly_to_set(text, file)
    else:
        commands = [(no, ln.strip()) for no, ln in enumerate(lines, 1) if ln.strip() and not ln.strip().startswith("#")]
    off = [tokens(c)[1:] for _, c in commands if c.startswith("deactivate ")]
    phys_mtu: dict[str, int] = {}
    inet_mtu: set[str] = set()
    tagged: set[str] = set()
    aggregates: list[tuple[IPv4Network, int]] = []
    terms: dict[tuple[str, str], Term] = {}
    filters: dict[tuple[str, str], Rule] = {}

    def iface(n: str, line: int) -> Iface:
        if n not in d.ifaces:
            d.ifaces[n] = Iface(name=n, line=line)
            if "." in n:
                base = n.split(".")[0]
                iface(base, line)
                d.ifaces[n].parent = base
                d.ifaces[n].shut = False
        return d.ifaces[n]

    for no, command in commands:
        w = tokens(command)
        if w[0] == "deactivate":
            continue
        if w[0] != "set":
            raise InputError(f"{file} line {no}: expected a line that starts with 'set', got '{command[:60]}'")
        w = w[1:]
        if any(w[: len(p)] == p for p in off):
            continue
        try:
            known = _line(d, w, no, command, iface, phys_mtu, inet_mtu, tagged, aggregates, terms, filters)
        except (ValueError, IndexError):
            raise InputError(f"{file} line {no}: cannot read '{command}'") from None
        if not known:
            d.unread.append((no, command))

    for i in d.ifaces.values():
        if i.parent:
            p = d.ifaces[i.parent]
            if i.name not in inet_mtu and i.parent in phys_mtu:
                # Junos counts the Ethernet header, and the VLAN tag, in the interface MTU.
                i.ip_mtu = phys_mtu[i.parent] - (18 if i.parent in tagged else 14)
            i.mtu_line = i.mtu_line or p.mtu_line
    for prefix, no in aggregates:
        d.statics.append(Static(prefix, None, no, iface="aggregate", preference=130))
    return d


def _line(d, w, no, command, iface, phys_mtu, inet_mtu, tagged, aggregates, terms, filters) -> bool:
    top = w[0]
    if top in HARMLESS_TOP:
        if w[:2] == ["system", "host-name"]:
            d.name = w[2]
        return True
    if top == "interfaces":
        return _interface(w[1:], no, iface, phys_mtu, inet_mtu, tagged)
    if top == "routing-options":
        if w[1] == "router-id":
            return True
        if w[1] == "autonomous-system":
            d.asn = int(w[2])
            return True
        if w[1:3] == ["static", "route"]:
            prefix = IPv4Network(w[3])
            s = next((x for x in d.statics if x.prefix == prefix), None)
            if s is None:
                s = Static(prefix, None, no, preference=5)
                d.statics.append(s)
            rest = w[4:]
            if rest and rest[0] == "next-hop":
                s.nexthop, s.line = IPv4Address(rest[1]), no
                return len(rest) == 2
            if rest and rest[0] in ("discard", "reject"):
                s.line = no
                return True
            if rest and rest[0] == "preference":
                s.preference = int(rest[1])
                return True
            return rest[:1] in (["no-readvertise"], ["tag"])
        if w[1:3] == ["aggregate", "route"]:
            aggregates.append((IPv4Network(w[3]), no))
            return len(w) == 4 or w[4] in ("discard", "reject", "policy")
        return False
    if top == "protocols":
        if w[1] in HARMLESS_PROTOCOLS:
            return True
        if w[1] == "ospf":
            d.ospf, d.ospf_line = True, d.ospf_line or no
            if w[2] == "area" and len(w) >= 6 and w[4] == "interface":
                n = w[5] if "." in w[5] else w[5] + ".0"
                i = iface(n, no)
                i.ospf_area = str(IPv4Address(int(w[3]))) if w[3].isdigit() else w[3]
                i.ospf_mtu_check = True
                rest = w[6:]
                if rest[:1] == ["metric"]:
                    i.ospf_cost = int(rest[1])
                elif rest[:1] == ["passive"]:
                    i.ospf_passive = True
                elif rest and rest[0] not in ("interface-type", "hello-interval", "dead-interval", "authentication",
                                              "bfd-liveness-detection"):  # fmt: skip
                    return False
                return True
            if w[2] == "export":
                d.ospf_exports += _values(w[3:])
                return True
            if w[2] == "overload":
                d.ospf_overload = True
                return len(w) == 3
            if w[2] == "reference-bandwidth":
                m = re.match(r"(\d+)([mgMG]?)$", w[3])
                scale = {"": 1e-6, "m": 1, "g": 1000}[m[2].lower()]
                d.ospf_reference = max(1, int(int(m[1]) * scale))
                return True
            return False
        if w[1] == "bgp" and w[2] == "group":
            g = d.bgp.setdefault(w[3], BgpGroup(w[3], no))
            rest = w[4:]
            if not rest:
                return True
            key = rest[0]
            if key == "type":
                g.external = rest[1] == "external"
            elif key == "peer-as":
                g.peer_as = int(rest[1])
            elif key == "local-address":
                g.local_address = IPv4Address(rest[1])
            elif key == "neighbor":
                g.neighbors.setdefault(IPv4Address(rest[1]), no)
                if len(rest) > 2:
                    if rest[2] == "peer-as":
                        g.peer_as = int(rest[3])
                    elif rest[2] not in ("description", "authentication-key", "hold-time"):
                        return False
            elif key == "import":
                g.imports += _values(rest[1:])
            elif key == "export":
                g.exports += _values(rest[1:])
            elif key not in ("description", "authentication-key", "hold-time", "log-updown", "bfd-liveness-detection"):
                return False
            return True
        return False
    if top == "policy-options":
        if w[1] == "prefix-list":
            entries = d.prefix_lists.setdefault(w[2], [])
            entries += [(IPv4Network(p), no) for p in _values(w[3:])]
            return True
        if w[1] == "policy-statement":
            pname, rest = w[2], w[3:]
            tname = "(unnamed)"
            if rest and rest[0] == "term":
                tname, rest = rest[1], rest[2:]
            d.policies.setdefault(pname, [])
            t = terms.get((pname, tname))
            if t is None:
                t = terms[(pname, tname)] = Term(no)
                d.policies[pname].append(t)
            return _policy(t, rest, no)
        return False
    if top == "firewall":
        if w[1:3] == ["family", "inet"]:
            w = w[3:]
        else:
            w = w[1:]
        if w[0] != "filter" or w[2] != "term":
            return False
        acl = d.acls.setdefault(w[1], Acl(w[1], no, default_permit=False))
        r = filters.get((w[1], w[3]))
        if r is None:
            r = filters[(w[1], w[3])] = Rule(True, no, f"term {w[3]}")
            acl.rules.append(r)
        return _filter(r, w[4:], no)
    return False


def _interface(w, no, iface, phys_mtu, inet_mtu, tagged) -> bool:
    n, rest = w[0], w[1:]
    i = iface(n, no)
    if not rest:
        return True
    key = rest[0]
    if key == "description":
        return True
    if key == "disable":
        i.shut = True
        return True
    if key == "mtu":
        phys_mtu[n] = int(rest[1])
        i.mtu_line = no
        return True
    if key in ("vlan-tagging", "flexible-vlan-tagging"):
        tagged.add(n)
        return True
    if key in ("gigether-options", "ether-options") and rest[1] == "802.3ad":
        i.member_of = rest[2]
        iface(rest[2], no)
        return True
    if key == "aggregated-ether-options":
        if rest[1] == "lacp":
            i.lacp = True
        elif rest[1] == "minimum-links":
            i.min_links = int(rest[2])
        else:
            return rest[1] in ("link-speed", "load-balance")
        return True
    if key != "unit":
        return key in ("hold-time", "speed", "gigether-options", "ether-options", "traps")
    u = iface(f"{n}.{rest[1]}", no)
    rest = rest[2:]
    if not rest or rest[0] == "description":
        return True
    if rest[0] == "vlan-id":
        u.tag = int(rest[1])
        return True
    if rest[0] == "disable":
        u.shut = True
        return True
    if rest[:2] != ["family", "inet"]:
        return False
    rest = rest[2:]
    if not rest:
        return True
    if rest[0] == "mtu":
        u.ip_mtu, u.mtu_line = int(rest[1]), no
        inet_mtu.add(u.name)
        return True
    if rest[0] == "filter" and rest[1] in ("input", "output"):
        if rest[1] == "input":
            u.acl_in, u.acl_in_line = rest[2], no
        else:
            u.acl_out, u.acl_out_line = rest[2], no
        return True
    if rest[0] != "address":
        return False
    addr = IPv4Interface(rest[1])
    if u.ip is not None and u.ip != addr:
        return False
    if u.ip is None:
        u.ip, u.line = addr, no
    rest = rest[2:]
    if not rest or rest[0] in ("primary", "preferred"):
        return True
    if rest[0] != "vrrp-group":
        return False
    v = next((x for x in u.vrrp if x.vrid == int(rest[1])), None)
    if v is None:
        v = Vrrp(int(rest[1]), line=no)
        u.vrrp.append(v)
    rest = rest[2:]
    if rest[0] == "virtual-address":
        v.vip, v.line = IPv4Address(_values(rest[1:])[0]), no
    elif rest[0] == "priority":
        v.priority, v.priority_line = int(rest[1]), no
    elif rest[:2] == ["track", "interface"] and rest[3] == "priority-cost":
        v.tracks.append((rest[2], int(rest[4])))
    else:
        return rest[0] in ("accept-data", "preempt", "advertise-interval", "authentication-type", "authentication-key")
    return True


def _policy(t: Term, w: list[str], no: int) -> bool:
    if not w:
        return True
    if w[0] == "from":
        w = _values(w[1:])
        if w[0] == "protocol":
            t.protocols += w[1:]
        elif w[0] == "prefix-list":
            t.prefix_lists += w[1:]
        elif w[0] == "route-filter" and len(w) == 3 and w[2] in ("exact", "orlonger", "longer"):
            t.prefixes.append((IPv4Network(w[1]), w[2], no))
        else:
            return False
        return True
    if w[0] == "then":
        w = _values(w[1:])
        if w[0] in ("accept", "reject"):
            t.accept, t.line = w[0] == "accept", no
        elif w[0] == "local-preference":
            t.local_pref = int(w[1])
        elif w[:2] == ["next-hop", "self"]:
            t.next_hop_self = True
        elif w[0] == "as-path-prepend":
            t.prepend += len(" ".join(w[1:]).split())
        else:
            return w[0] in ("community",)
        return True
    return False


def _filter(r: Rule, w: list[str], no: int) -> bool:
    if not w:
        return True
    if w[0] == "from":
        w = _values(w[1:])
        key, vals = w[0], w[1:]
        if key == "source-address":
            r.src += [_prefix(v) for v in vals]
        elif key == "destination-address":
            r.dst += [_prefix(v) for v in vals]
        elif key == "protocol" and len(vals) == 1:
            r.proto = vals[0]
        elif key in ("destination-port", "source-port"):
            for v in vals:
                v = str(PORTS.get(v, v))
                a, _, b = v.partition("-")
                (r.dport if key == "destination-port" else r.sport).append((int(a), int(b or a)))
        else:
            return False
        return True
    if w[0] == "then":
        if w[1] in ("accept", "discard", "reject"):
            r.permit, r.line = w[1] == "accept", no
            r.text = f"{r.text.split(' then ')[0]} then {w[1]}"
            return True
        return w[1] in ("count", "log", "syslog")
    return False
