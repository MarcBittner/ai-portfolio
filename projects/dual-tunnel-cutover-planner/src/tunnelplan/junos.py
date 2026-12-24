"""Junos: read set lines or braces, apply set and delete, and view the st0 tunnels."""

import ipaddress
import re
import shlex

from .crypto import AEAD, Esp, Ike
from .model import ConfigError, Interface, Route, Tunnel, View

VENDOR = "Juniper Junos"

# The statement before the last word is a single value: setting it again replaces it.
SINGLE = {"host-name", "description", "mtu", "authentication-method", "dh-group", "authentication-algorithm",
          "encryption-algorithm", "lifetime-seconds", "protocol", "keys", "ike-policy", "address-gw",
          "external-interface", "version", "bind-interface", "df-bit", "gateway-ref", "ipsec-policy",
          "establish-tunnels", "local-certificate", "next-hop", "mode", "preference"}
MODELLED = (("system", "host-name"), ("interfaces",), ("security", "ike"), ("security", "ipsec"),
            ("routing-options", "static"))
ALGS = {"3des-cbc": "3des", "sha1": "sha1", "sha-256": "sha256", "sha-384": "sha384", "sha-512": "sha512",
        "md5": "md5", "hmac-sha1-96": "sha1", "hmac-sha-256-128": "sha256", "hmac-sha-384": "sha384",
        "hmac-sha-512": "sha512", "hmac-md5-96": "md5"}


def _alg(word):
    m = re.match(r"aes-(\d+)-(cbc|gcm)$", word or "")
    return f"aes-{m[2]}-{m[1]}" if m else ALGS.get(word, word)


def _words(line):
    try:
        return shlex.split(line.replace("[", " [ ").replace("]", " ] "), comments=True)
    except ValueError as e:
        raise ConfigError(f"cannot read '{line}'") from e


def _expand(words):
    if "[" not in words:
        return [tuple(words)]
    a, b = words.index("["), words.index("]") if "]" in words else len(words)
    return [tuple(words[:a] + [w]) for w in words[a + 1:b]]


def _is_single(path):
    if len(path) < 2:
        return False
    if path[:3] == ("security", "ike", "gateway") and path[-2] == "address":
        return True
    if path[:3] == ("security", "ipsec", "vpn") and path[-2] == "gateway":
        return True
    return path[-2] in SINGLE


def _unbrace(text):
    parts = text.split("/*")
    text = parts[0] + " ".join(p.partition("*/")[2] for p in parts[1:])
    text = re.sub(r"#[^\n]*", " ", text)
    stack, out = [], []
    pieces = re.split(r"([{};])", text)
    for body, end in zip(pieces[::2], pieces[1::2], strict=False):
        words = " ".join(body.split())
        if end == "{":
            stack.append(words)
        elif end == ";":
            out.append("set " + " ".join([*stack, words]))
        elif not stack:
            raise ConfigError("braces do not balance")
        else:
            stack.pop()
    if stack:
        raise ConfigError("braces do not balance")
    return "\n".join(out)


def load(text):
    if "{" in text:
        text = _unbrace(text)
    cfg = []
    apply(cfg, text)
    if not cfg:
        raise ConfigError("no Junos set lines found. Paste a Cisco IOS XE or Junos config")
    return cfg


def apply(cfg, text):
    notes, paths = [], dict.fromkeys(cfg)
    single = {p[:-1]: p for p in cfg if _is_single(p)}
    for raw in text.replace("\r", "").split("\n"):
        line = raw.strip()
        if not line or line.startswith(("#", "!")) or line in ("configure", "commit", "commit check", "exit"):
            continue
        words = _words(line)
        verb, rest = words[0], words[1:]
        if verb not in ("set", "delete") or not rest:
            notes.append(f"'{line}' is not modelled")
            continue
        for path in _expand(rest):
            if verb == "set":
                if _is_single(path):
                    paths.pop(single.get(path[:-1]), None)
                    single[path[:-1]] = path
                paths[path] = None
                if not any(path[:len(m)] == m for m in MODELLED):
                    notes.append(f"'{line}' is not modelled")
            else:
                gone = [p for p in paths if p[:len(path)] == path]
                if not gone:
                    notes.append(f"'{line}' removes nothing")
                for p in gone:
                    del paths[p]
    cfg[:] = paths
    return notes


def _under(cfg, *path):
    return [p[len(path):] for p in cfg if p[:len(path)] == path]


def _value(cfg, *path):
    v = [p[0] for p in _under(cfg, *path) if p]
    return v[-1] if v else None


def _int(text, default, what):
    if text is None:
        return default
    m = re.search(r"\d+", text)
    if not m:
        raise ConfigError(f"{what}: expected a number, got '{text}'")
    return int(m[0])


def view(cfg):
    interfaces, notes, seen = {}, [], _under(cfg, "interfaces")
    mtu = {p[0]: p[2] for p in seen if len(p) > 2 and p[1] == "mtu"}
    for p in seen:
        if len(p) < 3 or p[1] != "unit":
            continue
        name = f"{p[0]}.{p[2]}"
        i = interfaces.setdefault(name, Interface(name, mtu=_int(mtu.get(p[0]), 1514, name)))
        if p[3:6] == ("family", "inet", "address") and len(p) > 6:
            try:
                net = ipaddress.ip_interface(p[6])
            except ValueError as e:
                raise ConfigError(f"{name}: bad address '{p[6]}'") from e
            i.ip, i.prefix = str(net.ip), net.network.prefixlen
        elif p[3:6] == ("family", "inet", "mtu") and len(p) > 6:
            i.mtu = _int(p[6], 1500, name)
    for i in interfaces.values():
        i.mtu = 1500 if i.mtu == 1514 else i.mtu
    routes = []
    for dest in dict.fromkeys(p[1] for p in _under(cfg, "routing-options", "static") if len(p) > 1 and p[0] == "route"):
        hop = _value(cfg, "routing-options", "static", "route", dest, "next-hop")
        address = hop and re.match(r"^\d+\.", hop)
        routes.append(Route(dest, None, None if address else hop, hop if address else None, 5))
    tunnels = {}
    for vpn in dict.fromkeys(p[0] for p in _under(cfg, "security", "ipsec", "vpn") if p):
        t = _tunnel(cfg, vpn, interfaces)
        tunnels[t.name] = t
    if _under(cfg, "protocols"):
        notes.append("'protocols': routes learned from a routing protocol are not modelled, only static ones")
    return View(VENDOR, _value(cfg, "system", "host-name"), interfaces, tunnels, routes, True, notes)


def _tunnel(cfg, vpn, interfaces):
    base = ("security", "ipsec", "vpn", vpn)
    st0 = _value(cfg, *base, "bind-interface") or f"vpn {vpn}"
    t = Tunnel(st0)
    unit = st0.split(".")[-1]
    t.mtu = _int(_value(cfg, "interfaces", "st0", "unit", unit, "family", "inet", "mtu"), None, st0)
    t.df_copied = _value(cfg, *base, "df-bit") in ("copy", "set")
    gw = _value(cfg, *base, "ike", "gateway")
    gate = ("security", "ike", "gateway", gw)
    t.peer = _value(cfg, *gate, "address")
    t.out_if = _value(cfg, *gate, "external-interface")
    if t.out_if and "." not in t.out_if:
        t.out_if += ".0"
    out = interfaces.get(t.out_if)
    t.local = out.ip if out else None
    if not t.local:
        t.problems.append(f"{st0}: external interface '{t.out_if or 'missing'}' has no address")
    if _value(cfg, *gate, "version") != "v2-only":
        t.problems.append(f"{st0}: gateway {gw} has no 'version v2-only', so it negotiates IKEv1")
    policy = _value(cfg, *gate, "ike-policy")
    lifetimes = []
    for n in [p[0] for p in _under(cfg, "security", "ike", "policy", policy, "proposals") if p]:
        p = ("security", "ike", "proposal", n)
        if not _under(cfg, *p):
            t.problems.append(f"{st0}: IKE proposal {n} does not exist")
            continue
        h, g = _alg(_value(cfg, *p, "authentication-algorithm")), _value(cfg, *p, "dh-group")
        t.ike.append(Ike(n, {_alg(_value(cfg, *p, "encryption-algorithm"))}, {h} if h else None, {h} if h else None,
                         {_int(g, 0, "dh-group")}))
        t.auth_local = _value(cfg, *p, "authentication-method")
        t.auth_remote.add(t.auth_local)
        lifetimes.append(_int(_value(cfg, *p, "lifetime-seconds"), 28800, "lifetime"))
    t.ike_life = min(lifetimes, default=28800)
    if not t.ike:
        t.problems.append(f"{st0}: no IKE proposal is left in policy {policy}")
    qname = _value(cfg, *base, "ike", "ipsec-policy")
    lifetimes = []
    for n in [p[0] for p in _under(cfg, "security", "ipsec", "policy", qname, "proposals") if p]:
        p = ("security", "ipsec", "proposal", n)
        if not _under(cfg, *p):
            t.problems.append(f"{st0}: IPsec proposal {n} does not exist")
            continue
        encr, integ = _alg(_value(cfg, *p, "encryption-algorithm")), _alg(_value(cfg, *p, "authentication-algorithm"))
        t.esp.append(Esp(n, encr or "none", None if encr in AEAD else integ))
        lifetimes.append(_int(_value(cfg, *p, "lifetime-seconds"), 3600, "lifetime"))
    t.child_life = min(lifetimes, default=3600)
    if not t.esp:
        t.problems.append(f"{st0}: no IPsec proposal is left in policy {qname}")
    t.pfs = _int(_value(cfg, "security", "ipsec", "policy", qname, "perfect-forward-secrecy", "keys"), None, "PFS")
    return t


def bridge(before, change):
    """Split a swap into 'accept both suites' and 'retire the old one'. Raises when Junos cannot hold both."""
    after = list(before)
    apply(after, change)
    for kind in ("ike", "ipsec"):
        for n in dict.fromkeys(p[0] for p in _under(before, "security", kind, "proposal") if p):
            now = _under(after, "security", kind, "proposal", n)
            if now and now != _under(before, "security", kind, "proposal", n):
                raise ConfigError(f"the change edits {n} in place; give the new suite its own name")
    for q in dict.fromkeys(p[0] for p in _under(before, "security", "ipsec", "policy") if p):
        path = ("security", "ipsec", "policy", q, "perfect-forward-secrecy", "keys")
        if _value(before, *path) != _value(after, *path):
            raise ConfigError(f"policy {q} holds one PFS group, so old and new cannot overlap")
    add, retire = [], []
    for line in change.replace("\r", "").split("\n"):
        w = _words(line) if line.strip() and not line.strip().startswith(("#", "!")) else []
        if w[:3] == ["delete", "security", "ike"] and "proposal" in w[3:4] or \
                w[:3] == ["delete", "security", "ipsec"] and "proposal" in w[3:4]:
            retire.append(line.strip())
        elif w[:2] == ["delete", "security"] and w[3:4] == ["policy"] and "proposals" in w:
            stem = tuple(w[1:w.index("proposals") + 1])
            old = [p[0] for p in _under(before, *stem)]
            named = [p[-1] for p in _expand(w[1:]) if len(p) > len(stem)]
            retire += [f"delete {' '.join(stem)} {n}" for n in named or old]
        elif line.strip():
            add.append(line.rstrip())
    merged = list(before)
    apply(merged, "\n".join(add))
    for policy in dict.fromkeys(p[0] for p in _under(merged, "security", "ike", "policy") if p):
        methods = {_value(merged, "security", "ike", "proposal", p[0], "authentication-method")
                   for p in _under(merged, "security", "ike", "policy", policy, "proposals") if p}
        if len(methods) > 1:
            raise ConfigError(f"policy {policy} would mix authentication methods, which Junos will not commit")
    return "\n".join(add) + "\n", "".join(r + "\n" for r in retire)


def load_copy(cfg):
    return list(cfg)
