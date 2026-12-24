"""Cisco IOS XE: read a running config, merge a change into it the way the CLI does, and view the tunnels."""

import ipaddress
import re

from .crypto import Esp, Ike
from .model import ConfigError, Interface, Route, Tunnel, View

VENDOR = "Cisco IOS XE"

# Setting one of these again replaces the old value; everything else in a section adds to a list.
SINGLE = sorted([
    "encryption", "integrity", "prf", "group", "set transform-set", "set pfs", "set ikev2-profile",
    "set security-association lifetime seconds", "ip address", "ip unnumbered", "ip mtu", "ip tcp adjust-mss",
    "tunnel source", "tunnel destination", "tunnel mode", "tunnel protection", "tunnel vrf", "mtu", "vrf forwarding",
    "lifetime", "authentication local", "pki trustpoint", "match fvrf", "description", "mode", "path", "args",
    "shutdown",
], key=len, reverse=True)
MODELLED = tuple(SINGLE) + ("proposal", "match identity", "match address local", "authentication remote",
                            "address-family", "dpd", "keyring")
SECTIONS = ("crypto ikev2 proposal", "crypto ikev2 policy", "crypto ikev2 profile", "crypto ipsec transform-set",
            "crypto ipsec profile", "interface", "vrf definition", "archive")
GLOBAL = re.compile(r"^(no\s+)?(crypto|interface|vrf definition|hostname|archive|router|line|banner|aaa|logging|ntp|"
                    r"snmp-server|access-list|version|service|username|enable|key|ip (route|access-list|domain|http|"
                    r"ssh|name-server|forward-protocol|cef|prefix-list|sla|vrf|bgp))\b")
NAMES = {"gi": "GigabitEthernet", "te": "TenGigabitEthernet", "tu": "Tunnel", "lo": "Loopback", "fa": "FastEthernet",
         "nu": "Null", "ce": "Cellular", "vl": "Vlan", "po": "Port-channel", "et": "Ethernet"}


def ifname(text):
    m = re.match(r"^([A-Za-z][A-Za-z-]*)\s*([\d/.:]+)$", text.strip())
    if not m:
        return text.strip()
    if m[1].lower().startswith(("twe", "hu", "fo")):
        return m[1] + m[2]
    return NAMES.get(m[1][:2].lower(), m[1]) + m[2]


def _key(sub):
    return next((k for k in SINGLE if sub == k or sub.startswith(k + " ")), None)


def load(text):
    cfg = {"globals": [], "sections": {}}
    apply(cfg, text)
    if not cfg["sections"]:
        raise ConfigError("no tunnel config found. Paste a Cisco IOS XE or Junos config")
    return cfg


def _header(line):
    """Section name, plus arguments that belong to the section rather than its name."""
    for kind in SECTIONS:
        if line == kind or line.startswith(kind + " "):
            words = line[len(kind):].split()
            if kind == "interface":
                return f"interface {ifname(' '.join(words))}", None
            if kind == "crypto ipsec transform-set":
                return f"{kind} {words[0]}" if words else kind, " ".join(words[1:]) or None
            return " ".join([kind, *words]), None
    return None, None


def apply(cfg, text):
    """Merge CLI lines. Returns notes on lines that had no effect or are not modelled."""
    notes, section, known = [], None, set(cfg["globals"])
    for raw in text.replace("\r", "").split("\n"):
        line = " ".join(raw.split())
        if not line or line.startswith("!") or line in ("end", "exit", "configure terminal", "conf t"):
            if line in ("exit", "end"):
                section = None
            continue
        if raw[0].isspace() and section is not None or section and not GLOBAL.match(line):
            _sub(cfg, section, line, notes)
            continue
        negated = line.startswith("no ")
        body = line[3:] if negated else line
        name, args = _header(body)
        if name and negated:
            section = None
            if cfg["sections"].pop(name, None) is None:
                notes.append(f"'{line}' removes nothing")
        elif name:
            section = name
            subs = cfg["sections"].setdefault(name, [])
            if args:
                subs[:] = [s for s in subs if not s.startswith("args ")] + [f"args {args}"]
        else:
            section = "other" if re.match(r"^(crypto|router|line|key|aaa|class-map|policy-map)\b", body) else None
            if negated:
                left = [g for g in cfg["globals"] if g != body and not g.startswith(body + " ")]
                if len(left) == len(cfg["globals"]):
                    notes.append(f"'{line}' removes nothing")
                cfg["globals"], known = left, set(left)
            else:
                if body.startswith("ip route ") or body not in known:
                    cfg["globals"].append(body)
                    known.add(body)
                if not body.startswith(("ip route ", "hostname ")):
                    notes.append(f"'{line}' is not modelled")
    return notes


def _sub(cfg, section, line, notes):
    if section == "other":
        return
    subs = cfg["sections"][section]
    if line.startswith("no "):
        body = line[3:]
        left = [s for s in subs if s != body and not s.startswith(body + " ")]
        if len(left) == len(subs) and body != "shutdown":
            notes.append(f"'{line}' removes nothing under '{section}'")
        subs[:] = left
        return
    if not any(line == m or line.startswith(m + " ") for m in MODELLED):
        notes.append(f"'{line}' under '{section}' is not modelled")
    key = _key(line)
    if key:
        subs[:] = [s for s in subs if _key(s) != key]
    if line not in subs:
        subs.append(line)


def _values(subs, key):
    return [s[len(key):].strip() for s in subs if s == key or s.startswith(key + " ")]


def _value(subs, key):
    v = _values(subs, key)
    return v[-1] if v else None


def _number(text, what):
    m = re.search(r"\d+", text or "")
    if not m:
        raise ConfigError(f"{what}: expected a number, got '{text}'")
    return int(m[0])


def _ike(name, subs):
    encr, words = set(), (_value(subs, "encryption") or "").split()
    for w in words:
        encr.add(w if w == "3des" or w.startswith("aes-") else f"?{w}")
    integ = set((_value(subs, "integrity") or "").replace("sha1", "sha").replace("sha ", "sha1 ").split())
    integ = {"sha1" if i == "sha" else i for i in integ}
    prf = {"sha1" if i in ("sha", "sha1") else i for i in (_value(subs, "prf") or "").split()}
    groups = {int(g) for g in (_value(subs, "group") or "").split() if g.isdigit()}
    return Ike(name, encr, integ or None, prf or integ or None, groups)


def _esp(name, subs):
    words, mode = (_value(subs, "args") or "").split(), (_value(subs, "mode") or "tunnel").split()[0]
    encr, integ = "none", None
    for i, w in enumerate(words):
        bits = words[i + 1] if i + 1 < len(words) and words[i + 1].isdigit() else "128"
        if w == "esp-gcm":
            encr = f"aes-gcm-{bits}"
        elif w == "esp-aes":
            encr = f"aes-cbc-{bits}"
        elif w == "esp-3des":
            encr = "3des"
        elif m := re.match(r"esp-(sha\d*|md5)-hmac$", w):
            integ = "sha1" if m[1] == "sha" else m[1]
    return Esp(name, encr, integ, mode)


def view(cfg):
    sec = cfg["sections"]
    interfaces, notes = {}, []
    for name, subs in sec.items():
        if not name.startswith("interface "):
            continue
        n, addr = name.split(" ", 1)[1], (_value(subs, "ip address") or "").split()
        mtu = _value(subs, "ip mtu") or _value(subs, "mtu")
        i = Interface(n, vrf=_value(subs, "vrf forwarding"), mtu=_number(mtu, n) if mtu else 1500)
        if len(addr) >= 2:
            try:
                net = ipaddress.ip_interface(f"{addr[0]}/{addr[1]}")
            except ValueError as e:
                raise ConfigError(f"{n}: bad address '{' '.join(addr)}'") from e
            i.ip, i.prefix = str(net.ip), net.network.prefixlen
        interfaces[n] = i
    tunnels = {n.split(" ", 1)[1]: _tunnel(n.split(" ", 1)[1], s, sec, interfaces)
               for n, s in sec.items() if n.startswith("interface Tunnel")}
    for g in cfg["globals"]:
        if re.match(r"router (bgp|ospf|eigrp)", g):
            notes.append(f"'{g}': routes learned from a routing protocol are not modelled, only static ones")
    host = next((g.split()[1] for g in reversed(cfg["globals"]) if g.startswith("hostname ")), None)
    return View(VENDOR, host, interfaces, tunnels, [r for g in cfg["globals"] if (r := _route(g))],
                bool(_value(sec.get("archive", []), "path")), notes)


def _route(line):
    w = line.split()
    if w[:2] != ["ip", "route"]:
        return None
    w, vrf = w[2:], None
    if w and w[0] == "vrf":
        vrf, w = w[1], w[2:]
    try:
        net = str(ipaddress.ip_network(f"{w[0]}/{w[1]}", strict=False))
        target, hop, distance = None, None, 1
        for x in w[2:]:
            if x in ("name", "tag", "track"):
                break
            if x.isdigit():
                distance = int(x)
            elif re.match(r"^\d+\.\d+\.\d+\.\d+$", x):
                hop = x
            else:
                target = ifname(x)
    except (ValueError, IndexError) as e:
        raise ConfigError(f"cannot read route '{line}'") from e
    return Route(net, vrf, target, hop, distance)


def _tunnel(name, subs, sec, interfaces):
    t = Tunnel(name)
    source = _value(subs, "tunnel source")
    if source:
        src = interfaces.get(ifname(source)) or next((i for i in interfaces.values() if i.ip == source), None)
        t.local, t.out_if = (src.ip, src.name) if src else (None, None)
    t.peer, t.vrf = _value(subs, "tunnel destination"), _value(subs, "tunnel vrf")
    t.shutdown = _value(subs, "shutdown") is not None
    t.gre = not (_value(subs, "tunnel mode") or "").startswith("ipsec")
    mtu = _value(subs, "ip mtu")
    t.mtu = _number(mtu, name) if mtu else None
    if not t.local:
        t.problems.append(f"{name}: tunnel source '{source or 'missing'}' has no address")
    elif interfaces[t.out_if].vrf != t.vrf:
        t.problems.append(f"{name}: tunnel vrf is {t.vrf or 'global'} but {t.out_if} is in "
                          f"{interfaces[t.out_if].vrf or 'global'}")
    prot = re.match(r"ipsec profile (\S+)", _value(subs, "tunnel protection") or "")
    profile = sec.get(f"crypto ipsec profile {prot[1]}") if prot else None
    if profile is None:
        t.problems.append(f"{name}: no IPsec profile protects this tunnel")
        return t
    for n in (_value(profile, "set transform-set") or "").split():
        ts = sec.get(f"crypto ipsec transform-set {n}")
        if ts is None:
            t.problems.append(f"{name}: transform-set {n} does not exist")
        else:
            t.esp.append(_esp(n, ts))
    pfs = _value(profile, "set pfs")
    t.pfs = _number(pfs or "group1", "set pfs") if pfs is not None else None
    life = _value(profile, "set security-association lifetime seconds")
    t.child_life = _number(life, "lifetime") if life else 3600
    pname = _value(profile, "set ikev2-profile")
    peers = sec.get(f"crypto ikev2 profile {pname}") if pname else None
    if peers is None:
        t.problems.append(f"{name}: no IKEv2 profile, so it would negotiate IKEv1")
        return t
    t.auth_local = _value(peers, "authentication local")
    t.auth_remote = {a.split()[0] for a in _values(peers, "authentication remote") if a}
    life = _value(peers, "lifetime")
    t.ike_life = _number(life, "lifetime") if life else 86400
    _policy(t, sec)
    return t


def _policy(t, sec):
    policies = {n: s for n, s in sec.items() if n.startswith("crypto ikev2 policy ")}

    def serves(subs):
        vrf = _value(subs, "match fvrf")
        local = _values(subs, "match address local")
        return (vrf == "any" or vrf == t.vrf) and (not local or t.local in local)

    chosen = next((s for s in policies.values() if serves(s)), None)
    if chosen is None:
        want = f"with 'match fvrf {t.vrf}'" if t.vrf else "for the global table"
        t.problems.append(f"{t.name}: no IKEv2 policy {want}, so the box would fall back to its built-in proposals")
        return
    for n in _values(chosen, "proposal"):
        p = sec.get(f"crypto ikev2 proposal {n}")
        if p is None:
            t.problems.append(f"{t.name}: IKEv2 proposal {n} does not exist")
        else:
            ike = _ike(n, p)
            t.ike.append(ike)
            if any("gcm" in e for e in ike.encr) and _value(p, "prf") is None:
                t.problems.append(f"{t.name}: IKEv2 proposal {n} uses GCM and needs a 'prf' line")
    if not t.ike:
        t.problems.append(f"{t.name}: no IKEv2 proposal is left in the policy")


def bridge(before, change):
    """Split a swap into 'accept both suites' and 'retire the old one'. Raises when IOS cannot hold both."""
    old = load_copy(before)
    new = load_copy(before)
    apply(new, change)
    osec, nsec = old["sections"], new["sections"]
    for name, subs in osec.items():
        if name.startswith(("crypto ikev2 proposal", "crypto ipsec transform-set")) and name in nsec \
                and nsec[name] != subs:
            raise ConfigError(f"the change edits {name.split()[-1]} in place; give the new suite its own name")
        if name.startswith("crypto ipsec profile") and name in nsec \
                and _value(subs, "set pfs") != _value(nsec[name], "set pfs"):
            raise ConfigError(f"{name}: a profile holds one PFS group, so old and new cannot overlap")
    add, retire, section = [], {}, None
    for raw in change.replace("\r", "").split("\n"):
        line = " ".join(raw.split())
        if not line or line.startswith("!"):
            continue
        name, _ = _header(line)
        if GLOBAL.match(line) and not (section and raw[0].isspace()):
            section = name
        if re.match(r"no crypto (ikev2 proposal|ipsec transform-set) ", line):
            retire.setdefault("", []).append(line)
        elif section and section.startswith("crypto ikev2 policy") and line.startswith("no proposal "):
            retire.setdefault(section, []).append(" " + line)
        elif section and section.startswith("crypto ipsec profile") and line.startswith("set transform-set "):
            fresh = line.split()[2:]
            kept = [n for n in (_value(osec.get(section, []), "set transform-set") or "").split() if n not in fresh]
            add.append(" set transform-set " + " ".join(fresh + kept))
            if kept:
                retire.setdefault(section, []).append(" " + line)
        else:
            add.append(raw.rstrip())
    tail = retire.pop("", [])
    return "\n".join(add) + "\n", "".join(f"{s}\n" + "".join(x + "\n" for x in v) for s, v in retire.items()) + \
        "".join(x + "\n" for x in tail)


def load_copy(cfg):
    return {"globals": list(cfg["globals"]), "sections": {k: list(v) for k, v in cfg["sections"].items()}}
