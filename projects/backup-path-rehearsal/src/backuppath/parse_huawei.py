"""Reader for Huawei CloudEngine (VRP) `display current-configuration`."""

from __future__ import annotations

import re
from ipaddress import IPv4Address, IPv4Interface, IPv4Network

from .model import Acl, Device, Iface, InputError, Rule, Static, Vrrp

# Lines that cannot change where a packet goes.
HARMLESS = re.compile(
    r"^(#|!|return|commit|quit|system-view|sysname|description|snmp|ntp|info-center|aaa|local-user|user-interface|"
    r"authentication|authorization|accounting|domain|ssh|stelnet|telnet|sftp|protocol inbound|idle-timeout|"
    r"undo telnet|undo shutdown|undo portswitch|undo stp disable|lldp|clock|header|device|set |diffserv|"
    r"stp mode|stp edged-port|stp bpdu|stp root-protection|stp loop-protection|undo port trunk allow-pass vlan 1$|"
    r"load-balance|lacp timeout|lacp priority|lacp preempt|trunkport|name |!Software|bfd$|storm|"
    r"port link-type access|undo ip address|arp |undo snmp|http|undo http|user-|level|ospf network-type|"
    r"ospf timer|ospf authentication|area-authentication|authentication-mode|step |statistics|traffic-filter acl .*stat|"
    r"vrrp vrid \d+ preempt|vrrp vrid \d+ authentication|bandwidth-reference 100$|router-id)",
    re.IGNORECASE,
)
PORTS = {"www": 80, "http": 80, "https": 443, "ssh": 22, "telnet": 23, "domain": 53, "snmp": 161, "bgp": 179}


def vlan_list(words: list[str], where: str) -> set[int]:
    if words == ["all"]:
        return set(range(1, 4095))
    out: set[int] = set()
    i = 0
    try:
        while i < len(words):
            a = int(words[i])
            if i + 2 < len(words) and words[i + 1] == "to":
                b = int(words[i + 2])
                i += 3
            else:
                b = a
                i += 1
            if not 1 <= a <= b <= 4094:
                raise ValueError
            out.update(range(a, b + 1))
    except ValueError:
        raise InputError(f"{where}: cannot read the VLAN list '{' '.join(words)}'") from None
    return out


def _bits(vlans: set[int]) -> int:
    return sum(1 << v for v in vlans)


def _wild(addr: str, wildcard: str) -> IPv4Network | None:
    if wildcard == "0":
        wildcard = "0.0.0.0"
    mask = int(IPv4Address(wildcard)) ^ 0xFFFFFFFF
    bits = f"{mask:032b}"
    if "01" in bits:
        return None
    return IPv4Network((int(IPv4Address(addr)) & mask, bits.count("1")))


def _acl_rule(text: str, line: int) -> Rule | None:
    w = text.split()
    if w[0] == "rule":
        w = w[1:]
    if w and w[0].isdigit():
        w = w[1:]
    if not w or w[0] not in ("permit", "deny"):
        return None
    rule = Rule(permit=w[0] == "permit", line=line, text=text)
    w = w[1:]
    if w and w[0] not in ("source", "destination"):
        rule.proto = w.pop(0)
    while w:
        key = w.pop(0)
        if key in ("source", "destination"):
            if w and w[0] == "any":
                w.pop(0)
                continue
            if len(w) < 2:
                return None
            net = _wild(w.pop(0), w.pop(0))
            if net is None:
                return None
            (rule.src if key == "source" else rule.dst).append(net)
        elif key in ("destination-port", "source-port"):
            target = rule.dport if key == "destination-port" else rule.sport
            op = w.pop(0) if w else ""
            count = 2 if op == "range" else 1
            if op not in ("eq", "range") or len(w) < count:
                return None
            nums = [PORTS.get(x) or (int(x) if x.isdigit() else -1) for x in w[:count]]
            if -1 in nums:
                return None
            w = w[count:]
            target.append((nums[0], nums[-1]))
        elif key in ("logging", "counting"):
            continue
        else:
            return None
    return rule


def parse(name: str, file: str, text: str) -> Device:
    lines = text.splitlines()
    d = Device(name=name, vendor="huawei", file=file, lines=lines, is_switch=True)
    ctx: tuple[str, object] = ("", None)
    networks: list[tuple[IPv4Network, str]] = []
    silent: set[str] = set()
    silent_all = False
    area = ""
    skipping = False
    l2_mtu: dict[str, int] = {}

    def iface(n: str, line: int) -> Iface:
        if n not in d.ifaces:
            i = Iface(name=n, line=line)
            if m := re.match(r"Vlanif(\d+)$", n):
                i.svi = int(m[1])
            elif m := re.match(r"(.+)\.(\d+)$", n):
                i.parent = m[1]
            elif not n.lower().startswith(("loopback", "meth", "null")):
                i.l2 = True
                i.allowed = 1 << 1
            d.ifaces[n] = i
        return d.ifaces[n]

    for no, raw in enumerate(lines, 1):
        t = raw.strip()
        if not t:
            continue
        if not raw.startswith(" "):
            skipping = False
            ctx = ("", None)
        where = f"{file} line {no}"
        w = t.split()
        try:
            if t == "#":
                ctx = ("", None)
            elif not raw.startswith(" ") and w[0] == "interface" and len(w) >= 2:
                ctx = ("if", iface("".join(w[1:]), no))
            elif w[0] == "sysname":
                d.name = w[1]
            elif w[:2] == ["vlan", "batch"]:
                d.vlans |= vlan_list(w[2:], where)
                d.vlan_line = no
            elif w[0] == "vlan" and len(w) == 2 and w[1].isdigit():
                d.vlans.add(int(w[1]))
                d.vlan_line = d.vlan_line or no
                ctx = ("vlan", None)
            elif t.startswith("stp instance 0 priority") and ctx[0] != "if":
                d.stp_priority, d.stp_line = int(w[4]), no
            elif t == "stp instance 0 root primary" and ctx[0] != "if":
                d.stp_priority, d.stp_line = 0, no
            elif t == "stp instance 0 root secondary" and ctx[0] != "if":
                d.stp_priority, d.stp_line = 4096, no
            elif t == "stp disable" and ctx[0] != "if":
                d.stp_off = True
            elif t in ("stp enable",):
                pass
            elif w[0] == "acl":
                ident = next((x for x in reversed(w[1:]) if x not in ("number", "name", "advance", "basic")), "")
                if "name" in w:
                    ident = w[w.index("name") + 1]
                d.acls[ident] = Acl(ident, no, default_permit=True)
                ctx = ("acl", d.acls[ident])
            elif w[0] == "ospf" and not raw.startswith(" "):
                d.ospf, d.ospf_line, ctx = True, no, ("ospf", None)
            elif w[:2] == ["ip", "route-static"]:
                rest = w[2:]
                if len(rest) < 3 or rest[0] == "vpn-instance":
                    d.unread.append((no, t))
                    continue
                prefix = IPv4Network(f"{rest[0]}/{rest[1]}")
                rest = rest[2:]
                s = Static(prefix, None, no, preference=60)
                if not re.match(r"\d+\.\d+\.\d+\.\d+$", rest[0]) and rest[0].upper() != "NULL0":
                    s.iface = rest.pop(0)
                if rest and re.match(r"\d+\.\d+\.\d+\.\d+$", rest[0]):
                    s.nexthop = IPv4Address(rest.pop(0))
                elif rest and rest[0].upper() == "NULL0":
                    rest.pop(0)
                if len(rest) >= 2 and rest[0] == "preference":
                    s.preference = int(rest[1])
                    rest = rest[2:]
                if rest and rest[0] != "description":
                    d.unread.append((no, t))
                d.statics.append(s)
            elif ctx[0] == "acl" and w[0] == "rule":
                rule = _acl_rule(t, no)
                if rule:
                    ctx[1].rules.append(rule)  # type: ignore[attr-defined]
                elif not (len(w) > 2 and w[2] == "description"):
                    d.unread.append((no, t))
            elif ctx[0] == "ospf" and raw.startswith(" "):
                if w[0] == "area":
                    area = str(IPv4Address(int(w[1]))) if w[1].isdigit() else w[1]
                elif w[0] == "network" and len(w) >= 3:
                    net = _wild(w[1], w[2])
                    if net is None:
                        d.unread.append((no, t))
                    else:
                        networks.append((net, area))
                elif w[0] == "silent-interface":
                    silent_all = silent_all or w[1] == "all"
                    silent.add(w[1])
                elif w[:2] == ["undo", "silent-interface"]:
                    silent.discard(w[2])
                elif w[0] == "default-route-advertise":
                    d.ospf_default, d.ospf_default_line = True, no
                    d.ospf_default_always = "always" in w
                elif w[0] == "stub-router":
                    d.ospf_overload = True
                elif w[0] == "bandwidth-reference":
                    d.ospf_reference = int(w[1])
                elif t == "import-route static":
                    d.ospf_import_static = True
                elif not HARMLESS.match(t):
                    d.unread.append((no, t))
            elif ctx[0] == "if" and raw.startswith(" "):
                i: Iface = ctx[1]  # type: ignore[assignment]
                if w[0] == "eth-trunk":
                    i.member_of = f"Eth-Trunk{w[1]}"
                elif t in ("undo portswitch",):
                    i.l2, i.allowed = False, 0
                elif t == "shutdown":
                    i.shut = True
                elif w[:2] == ["port", "link-type"]:
                    if w[2] not in ("access", "trunk", "hybrid"):
                        d.unread.append((no, t))
                    i.trunk = w[2] == "trunk"
                    if w[2] == "hybrid":
                        d.unread.append((no, t))
                    if i.trunk and not i.allowed_line:
                        i.allowed_line = no
                elif w[:3] == ["port", "default", "vlan"]:
                    i.pvid = int(w[3])
                elif w[:4] == ["port", "trunk", "pvid", "vlan"]:
                    i.pvid = int(w[4])
                elif w[:4] == ["port", "trunk", "allow-pass", "vlan"]:
                    i.allowed |= _bits(vlan_list(w[4:], where))
                    i.allowed_line = no
                elif w[:5] == ["undo", "port", "trunk", "allow-pass", "vlan"]:
                    i.allowed &= ~_bits(vlan_list(w[5:], where))
                elif w[0] == "mode":
                    i.lacp = w[1].startswith("lacp")
                elif w[:2] == ["least", "active-linknumber"]:
                    i.min_links = int(w[2])
                elif w[:2] == ["ip", "address"]:
                    if len(w) > 4:
                        d.unread.append((no, t))
                    else:
                        i.ip = IPv4Interface(f"{w[2]}/{w[3]}")
                elif w[0] == "mtu":
                    i.ip_mtu, i.mtu_line = int(w[1]), no
                elif w[0] == "jumboframe" and w[-1].isdigit():
                    l2_mtu[i.name] = int(w[-1])
                    i.mtu_line = i.mtu_line or no
                elif w[:3] == ["dot1q", "termination", "vid"]:
                    i.tag = int(w[3])
                elif w[:2] == ["vrrp", "vrid"]:
                    v = next((x for x in i.vrrp if x.vrid == int(w[2])), None)
                    if v is None:
                        v = Vrrp(int(w[2]), line=no)
                        i.vrrp.append(v)
                    if w[3] == "virtual-ip":
                        v.vip, v.line = IPv4Address(w[4]), no
                    elif w[3] == "priority":
                        v.priority, v.priority_line = int(w[4]), no
                    elif w[3:5] == ["track", "interface"] and "reduced" in w:
                        v.tracks.append((w[5], int(w[w.index("reduced") + 1])))
                    elif w[3] not in ("preempt", "authentication-mode", "timer", "description"):
                        d.unread.append((no, t))
                elif w[:2] == ["ospf", "cost"]:
                    i.ospf_cost = int(w[2])
                elif w[:2] == ["ospf", "enable"] and "area" in w:
                    a = w[w.index("area") + 1]
                    i.ospf_area = str(IPv4Address(int(a))) if a.isdigit() else a
                elif t == "ospf mtu-enable":
                    i.ospf_mtu_check = True
                elif w[0] == "traffic-filter" and "acl" in w:
                    ident = w[w.index("acl") + 1]
                    if ident == "name":
                        ident = w[w.index("acl") + 2]
                    if "inbound" in w:
                        i.acl_in, i.acl_in_line = ident, no
                    if "outbound" in w:
                        i.acl_out, i.acl_out_line = ident, no
                elif t == "stp disable":
                    i.stp_off = True
                elif t.startswith(("stp instance 0 cost", "stp cost")):
                    i.stp_cost = int(w[-1])
                elif not HARMLESS.match(t):
                    d.unread.append((no, t))
            elif ctx[0] == "vlan" and raw.startswith(" ") or skipping and raw.startswith(" "):
                pass
            elif HARMLESS.match(t):
                skipping = True
            else:
                d.unread.append((no, t))
        except InputError:
            raise
        except (ValueError, IndexError):
            raise InputError(f"{where}: cannot read '{t}'") from None

    if silent_all:
        silent |= set(d.ifaces)
    for i in d.ifaces.values():
        if i.name in l2_mtu:
            i.frame_max = l2_mtu[i.name]
        if i.ip and not i.ospf_area:
            best = max((n for n in networks if i.ip.ip in n[0]), key=lambda n: n[0].prefixlen, default=None)
            if best:
                i.ospf_area = best[1] or "0.0.0.0"
        if i.name in silent or i.name.lower().startswith("loopback"):
            i.ospf_passive = True
    d.ospf = d.ospf or any(i.ospf_area for i in d.ifaces.values())
    return d
