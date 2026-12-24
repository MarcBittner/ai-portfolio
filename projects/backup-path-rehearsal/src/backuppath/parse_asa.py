"""Reader for a Cisco ASA `show running-config`."""

from __future__ import annotations

import re
from ipaddress import IPv4Address, IPv4Interface, IPv4Network

from .model import Acl, CryptoEntry, Device, Iface, InputError, Nat, Rule, Static

ANY = IPv4Network("0.0.0.0/0")
PORTS = {"www": 80, "http": 80, "https": 443, "ssh": 22, "telnet": 23, "domain": 53, "smtp": 25, "ldap": 389,
         "ldaps": 636, "snmp": 161, "sqlnet": 1521, "bgp": 179}  # fmt: skip
HARMLESS = re.compile(
    r"^(!|:|hostname|domain-name|enable|passwd|password|names|description|no |ASA Version|Cryptochecksum|end$|exit$|"
    r"boot|ftp|clock|dns |pager|logging|asdm|arp timeout|timeout|aaa|username|snmp-server|http|ssh|telnet|console|"
    r"threat-detection|ntp|dynamic-access|webvpn|anyconnect|group-policy|tunnel-group|class-map|policy-map|service-policy|"
    r"prompt|call-home|crypto ikev[12] (enable|policy)|crypto isakmp|crypto ca|crypto key|banner|speed|duplex|"
    r"management-only|lacp|port-channel load-balance|icmp unreachable|failover (lan interface|interface ip|key|polltime|"
    r"replication)|crypto map \S+ \d+ set (security-association|pfs|ikev2 pre-shared|reverse-route)|sysopt connection "
    r"(permit-vpn|tcpmss)|user-identity|xlate|terminal|privilege|quit$|ip local pool|object service|icmp permit)",
    re.IGNORECASE,
)


def parse(name: str, file: str, text: str) -> Device:
    lines = text.splitlines()
    d = Device(name=name, vendor="asa", file=file, lines=lines)
    objects: dict[str, list[IPv4Network]] = {"any": [ANY], "any4": [ANY]}
    object_nats: list[tuple[str, int, str]] = []
    mtus: dict[str, tuple[int, int]] = {}
    groups: list[tuple[str, str, int]] = []
    crypto: dict[tuple[str, int], CryptoEntry] = {}
    ctx: tuple[str, object] = ("", None)

    def net(words: list[str]) -> list[IPv4Network]:
        """Take one address expression off the front of `words`."""
        w = words.pop(0)
        if w in ("any", "any4"):
            return [ANY]
        if w == "host":
            return [IPv4Network(words.pop(0) + "/32")]
        if w in ("object", "object-group"):
            key = words.pop(0)
            if key not in objects:
                raise InputError(f"{file} line {no}: '{key}' is used before it is defined")
            return objects[key]
        return [IPv4Network(f"{w}/{words.pop(0)}")]

    for no, raw in enumerate(lines, 1):
        t = raw.strip()
        if not t or t.startswith(("!", ":")):
            if t.startswith("!"):
                ctx = ("", None)
            continue
        w = t.split()
        inner = raw.startswith(" ")
        try:
            if not inner:
                ctx = ("", None)
            if inner and ctx[0] == "if":
                i: Iface = ctx[1]  # type: ignore[assignment]
                if w[0] == "channel-group":
                    i.member_of = f"Port-channel{w[1]}"
                    agg = d.ifaces.setdefault(i.member_of, Iface(i.member_of, no))
                    agg.lacp = w[3] in ("active", "passive")
                elif w[0] == "nameif":
                    i.nameif = w[1]
                    i.level = 100 if w[1] == "inside" else i.level
                elif w[0] == "security-level":
                    i.level = int(w[1])
                elif w[0] == "vlan":
                    i.tag = int(w[1])
                elif t == "shutdown":
                    i.shut = True
                elif w[:2] == ["ip", "address"]:
                    if w[2] in ("dhcp", "pppoe"):
                        d.unread.append((no, t))
                        continue
                    i.ip = IPv4Interface(f"{w[2]}/{w[3]}")
                    if len(w) > 5 and w[4] == "standby":
                        i.standby = IPv4Address(w[5])
                elif w[:2] == ["port-channel", "min-bundle"]:
                    i.min_links = int(w[2])
                elif not HARMLESS.match(t):
                    d.unread.append((no, t))
            elif inner and ctx[0] == "object":
                key = str(ctx[1])
                if w[0] == "nat":
                    object_nats.append((key, no, t))
                elif w[0] == "host":
                    objects[key] = [IPv4Network(w[1] + "/32")]
                elif w[0] == "subnet":
                    objects[key] = [IPv4Network(f"{w[1]}/{w[2]}")]
                elif w[0] == "network-object":
                    rest = w[1:]
                    objects[key] = objects.get(key, []) + net(rest)
                elif w[0] == "group-object":
                    objects[key] = objects.get(key, []) + objects[w[1]]
                elif w[0] != "description":
                    d.unread.append((no, t))
            elif inner and ctx[0] == "proposal":
                key = str(ctx[1])
                if w[0] == "protocol":
                    d.proposals[key] = d.proposals[key] | {f"{w[2]} {x}" for x in w[3:]}
            elif inner and ctx[0] == "skip":
                pass
            elif w[0] == "interface":
                n = w[1]
                i = d.ifaces.setdefault(n, Iface(n))
                i.line = no
                if "." in n:
                    i.parent = n.rsplit(".", 1)[0]
                ctx = ("if", i)
            elif w[0] == "hostname":
                d.name = w[1]
            elif w[:2] in (["object", "network"], ["object-group", "network"]):
                ctx = ("object", w[2])
            elif w[0] == "access-list" and len(w) > 2:
                if w[2] == "remark":
                    continue
                acl = d.acls.setdefault(w[1], Acl(w[1], no, default_permit=False))
                rule = _ace(w[2:], t, no, net)
                if rule is None:
                    d.unread.append((no, t))
                elif rule.proto != "inactive":
                    acl.rules.append(rule)
            elif w[0] == "access-group":
                if len(w) == 5 and w[2] in ("in", "out"):
                    groups.append((w[4], f"{w[2]} {w[1]}", no))
                else:
                    d.unread.append((no, t))
            elif w[0] == "mtu":
                mtus[w[1]] = (int(w[2]), no)
            elif w[0] == "route":
                s = Static(IPv4Network(f"{w[2]}/{w[3]}"), IPv4Address(w[4]), no, iface=w[1], preference=1)
                if len(w) > 5 and w[5].isdigit():
                    s.preference = int(w[5])
                if "track" in w:
                    d.unread.append((no, t))
                d.statics.append(s)
            elif t == "failover":
                d.failover, d.failover_line = True, no
            elif w[:2] == ["failover", "link"]:
                d.stateful = True
            elif w[:3] == ["failover", "lan", "unit"]:
                pass
            elif w[0] == "monitor-interface":
                d.monitored.add(w[1])
            elif w[:3] == ["no", "monitor-interface", w[-1]]:
                d.monitored.discard(w[-1])
            elif t == "same-security-traffic permit inter-interface":
                d.same_level_ok = True
            elif w[0] == "nat":
                nat = _manual_nat(w, no, objects)
                if nat:
                    d.nats.append(nat)
                else:
                    d.unread.append((no, t))
            elif w[:3] == ["crypto", "ipsec", "ikev2"] and w[3] == "ipsec-proposal":
                d.proposals[w[4]] = frozenset()
                ctx = ("proposal", w[4])
            elif w[:3] == ["crypto", "ipsec", "ikev1"] and w[3] == "transform-set":
                d.proposals[w[4]] = frozenset(w[5:])
            elif w[:2] == ["crypto", "map"] and w[3] == "interface":
                d.crypto_if[w[4]] = w[2]
            elif w[:2] == ["crypto", "map"] and w[3].isdigit():
                e = crypto.setdefault((w[2], int(w[3])), CryptoEntry(int(w[3]), no, map_name=w[2]))
                if w[4:6] == ["match", "address"]:
                    e.acl, e.line = w[6], no
                elif w[4:6] == ["set", "peer"]:
                    e.peers = [IPv4Address(x) for x in w[6:]]
                elif w[4] == "set" and w[5] in ("ikev1", "ikev2") and w[6] in ("transform-set", "ipsec-proposal"):
                    e.proposals += w[7:]
                elif not HARMLESS.match(t):
                    d.unread.append((no, t))
            elif inner and ctx == ("", None):
                pass
            elif HARMLESS.match(t):
                ctx = ("skip", None)
            else:
                d.unread.append((no, t))
        except InputError:
            raise
        except (ValueError, IndexError, KeyError):
            raise InputError(f"{file} line {no}: cannot read '{t}'") from None

    for key, no, t in object_nats:
        m = re.match(r"nat \((\S+?),(\S+?)\) (static|dynamic) (\S+)$", t)
        mapped: IPv4Address | None = None
        ok = m is not None
        if m and m[4] != "interface":
            if m[4] in objects and objects[m[4]][0].prefixlen == 32:
                mapped = objects[m[4]][0].network_address
            elif re.match(r"[\d.]+$", m[4]):
                mapped = IPv4Address(m[4])
            else:
                ok = False
        if m and m[3] == "static" and (mapped is None or objects.get(key, [ANY])[0].prefixlen != 32):
            ok = False
        if not ok or m is None or key not in objects:
            d.unread.append((no, t))
            continue
        d.nats.append(Nat(m[3], m[1], m[2], objects[key], no, mapped=mapped))
    # ASA evaluates manual rules first, then object statics, then object dynamics.
    d.nats.sort(key=lambda n: {"identity": 0, "static": 1, "dynamic": 2}[n.kind])
    for i in d.ifaces.values():
        if i.nameif in mtus:
            i.ip_mtu, i.mtu_line = mtus[i.nameif]
    for nameif, what, no in groups:
        i2 = d.by_nameif(nameif)
        if i2 is None:
            raise InputError(f"{file} line {no}: no interface is named '{nameif}'")
        direction, acl_name = what.split(" ", 1)
        if acl_name not in d.acls:
            raise InputError(f"{file} line {no}: access-list '{acl_name}' does not exist")
        if direction == "in":
            i2.acl_in, i2.acl_in_line = acl_name, no
        else:
            i2.acl_out, i2.acl_out_line = acl_name, no
    d.crypto = [crypto[k] for k in sorted(crypto)]
    return d


def _ace(w: list[str], text: str, no: int, net) -> Rule | None:
    w = list(w)
    if w[0] == "extended":
        w.pop(0)
    if w[0] not in ("permit", "deny"):
        return None
    if w[-1] == "inactive":
        return Rule(True, no, text, proto="inactive")
    rule = Rule(w.pop(0) == "permit", no, text)
    if w[0] in ("object", "object-group"):
        return None
    rule.proto = w.pop(0)
    ports: list[list[tuple[int, int]]] = []
    for target in (rule.src, rule.dst):
        target += net(w)
        found: list[tuple[int, int]] = []
        if w and w[0] in ("eq", "range"):
            count = 1 if w.pop(0) == "eq" else 2
            nums = [PORTS.get(x) or int(x) for x in w[:count]]
            del w[:count]
            found = [(nums[0], nums[-1])]
        ports.append(found)
    rule.sport, rule.dport = ports
    if w and w[0] != "log":
        return None
    return rule


def _manual_nat(w: list[str], no: int, objects) -> Nat | None:
    """Only the identity form (VPN exemption) is modelled: source static A A destination static B B."""
    m = re.match(r"nat \((\S+?),(\S+?)\) source static (\S+) (\S+) destination static (\S+) (\S+)( |$)", " ".join(w))
    if not m or m[3] != m[4] or m[5] != m[6]:
        return None
    return Nat("identity", m[1], m[2], objects[m[3]], no, peer=objects[m[5]])
