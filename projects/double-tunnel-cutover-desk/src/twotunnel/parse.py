"""Reads Cisco IOS XE running configs and Junos `display set` output into one model."""
import re
from ipaddress import AddressValueError, IPv4Address, IPv4Interface, IPv4Network, NetmaskValueError

from .model import Device, Iface, InputError, Prop, Trust, Vpn

VENDORS = {"cisco": "Cisco IOS XE", "junos": "Juniper Junos"}
AUTH = {"ecdsa-sig": "ecdsa", "rsa-sig": "rsa", "pre-share": "psk"}


def detect(text: str) -> str:
    lines = [ln for ln in text.splitlines() if ln.strip()]
    if not lines:
        raise InputError("The config is empty")
    if sum(ln.startswith(("set ", "delete ")) for ln in lines) > len(lines) / 2:
        return "junos"
    if any(ln.startswith(("hostname ", "crypto ", "interface ")) for ln in lines):
        return "cisco"
    if any(ln.rstrip().endswith("{") for ln in lines):
        raise InputError("This is Junos in curly brackets. Paste the output of: show configuration | display set")
    raise InputError("Not a Cisco IOS XE running config and not Junos 'display set' output")


def parse(text: str) -> Device:
    vendor = detect(text)
    try:
        dev = _cisco(text) if vendor == "cisco" else _junos(text)
    except (AddressValueError, NetmaskValueError) as e:
        raise InputError(f"An address cannot be read: {e}") from None
    if not dev.hostname:
        raise InputError("The config has no hostname")
    return dev


# Lines that change neither the tunnel nor which certificate is accepted.
IOS_PLAIN_PKI = re.compile(r"(no )?(enrollment|subject-name|subject-alt-name|eckeypair|rsakeypair|serial-number|fqdn|"
                           r"ip-address|usage|hash|auto-enroll|source interface|description)\b")
IOS_PLAIN_TUNNEL = re.compile(r"tunnel mode ipsec ipv4$|description |ip address |ip mtu |(no )?shutdown$|"
                              r"ip tcp adjust-mss |keepalive|load-interval |bandwidth |delay |no ip ")


def blocks(text: str):
    """(line number, header, [(line number, child)]) for every top-level IOS line."""
    out: list[tuple[int, str, list[tuple[int, str]]]] = []
    for n, raw in enumerate(text.splitlines(), 1):
        line = raw.rstrip()
        if not line.strip() or line.strip().startswith("!") or line.strip() in ("end", "exit"):
            continue
        if raw[0] == " " and out:
            out[-1][2].append((n, line.strip()))
        else:
            out.append((n, line.strip(), []))
    return out


def _num(word: str, line: int) -> int:
    if not word.isdigit() or len(word) > 9:
        raise InputError(f"Line {line}: expected a number, found '{word[:30]}'")
    return int(word)


def _group(word: str, line: int) -> int:
    return _num(word.removeprefix("group"), line)


def _cisco_esp(name: str, words: list[str], line: int) -> Prop:
    p = Prop(name, line)
    i = 0
    while i < len(words):
        w = words[i]
        size = words[i + 1] if i + 1 < len(words) and words[i + 1].isdigit() else None
        if w in ("esp-gcm", "esp-gmac"):
            p.enc.append(("aes-gcm-" if w == "esp-gcm" else "gmac-") + (size or "128"))
        elif w == "esp-aes":
            p.enc.append("aes-cbc-" + (size or "128"))
        elif w.startswith("esp-") and w.endswith("-hmac"):
            p.integ.append(w[4:-5])
        elif not w.isdigit():
            p.enc.append(w.removeprefix("esp-"))
        i += 1
    return p


def _cisco(text: str) -> Device:
    d = Device("cisco")
    props: dict[str, Prop] = {}
    policy: list[tuple[str, str, int]] = []
    policies: list[str] = []
    profiles: dict[str, dict] = {}
    sets: dict[str, Prop] = {}
    ipsec: dict[str, dict] = {}
    global_life = (3600, 0)
    tunnels = []
    for n, head, kids in blocks(text):
        w = head.split()
        if w[0] == "hostname" and len(w) > 1:
            d.hostname = w[1]
        elif head.startswith("crypto ikev2 proposal ") and len(w) > 3:
            p = props[w[3]] = Prop(w[3], n)
            for k, line in kids:
                a, *rest = line.split()
                if a == "encryption":
                    p.enc = [r if r != "3des" else "3des-cbc" for r in rest]
                elif a == "integrity":
                    p.integ = rest
                elif a == "prf":
                    p.prf = rest
                elif a == "group":
                    p.dh = [_group(r, k) for r in rest]
                else:
                    d.unread.append((line, k))
            if not p.prf:
                p.prf = list(p.integ)
        elif head.startswith("crypto ikev2 policy ") and len(w) > 3:
            policies.append(w[3])
            for k, line in kids:
                a = line.split()
                if a[0] == "proposal" and len(a) > 1:
                    policy.append((w[3], a[1], k))
                elif line != "match fvrf any":
                    d.unread.append((line, k))
        elif head.startswith("crypto ikev2 profile ") and len(w) > 3:
            pr = profiles[w[3]] = {"line": n, "tps": [], "life": (86400, n), "al": None, "ar": None, "aline": n}
            for k, line in kids:
                a = line.split()
                if line.startswith("match identity remote ") and len(a) > 4:
                    pr["rid"] = a[-1]
                elif line.startswith("identity local fqdn ") and len(a) > 3:
                    pr["lid"] = a[3]
                elif line.startswith("authentication ") and len(a) > 2:
                    pr["al" if a[1] == "local" else "ar"] = AUTH.get(a[2], a[2])
                    pr["aline"] = k
                elif line.startswith("pki trustpoint ") and len(a) > 2:
                    pr["tps"].append((a[2], a[3] if len(a) > 3 else "", k))
                elif a[0] == "lifetime" and len(a) == 2:
                    pr["life"] = (_num(a[1], k), k)
                elif a[0] not in ("dpd", "description", "nat", "keyring"):
                    d.unread.append((line, k))
        elif head.startswith("crypto ipsec transform-set ") and len(w) > 4:
            sets[w[3]] = _cisco_esp(w[3], w[4:], n)
            d.unread += [(line, k) for k, line in kids if line not in ("mode tunnel", "mode transport")]
        elif head.startswith("crypto ipsec profile ") and len(w) > 3:
            ip = ipsec[w[3]] = {"sets": [], "pfs": None, "pfs_line": n, "life": None, "ike": None, "line": n}
            for k, line in kids:
                a = line.split()
                if line.startswith("set transform-set "):
                    ip["sets"] = [(s, k) for s in a[2:]]
                elif line.startswith("set pfs ") and len(a) > 2:
                    ip["pfs"], ip["pfs_line"] = _group(a[2], k), k
                elif line.startswith("set security-association lifetime seconds ") and len(a) > 4:
                    ip["life"] = (_num(a[4], k), k)
                elif line.startswith("set ikev2-profile ") and len(a) > 2:
                    ip["ike"] = a[2]
                elif a[0] != "description" and not line.startswith("set security-association lifetime kilobytes "):
                    d.unread.append((line, k))
        elif head.startswith("crypto ipsec security-association lifetime seconds ") and len(w) > 5:
            global_life = (_num(w[5], n), n)
        elif head.startswith("crypto pki trustpoint ") and len(w) > 3:
            t = d.trusts[w[3]] = Trust(w[3], n)
            for k, line in kids:
                a = line.split()
                if a[0] == "revocation-check":
                    methods = a[1:]
                    if "ocsp" in methods:
                        d.unread.append((line, k))
                    t.mode = "none" if methods[:1] == ["none"] else "soft" if "none" in methods else "strict"
                    t.line = k
                elif " override cdp url " in line:
                    t.url = a[-1]
                elif not IOS_PLAIN_PKI.match(line):
                    d.unread.append((line, k))
        elif head.startswith("interface ") and len(w) > 1:
            i = d.ifaces[w[1]] = Iface(w[1], n)
            tun = {"name": w[1], "line": n}
            for k, line in kids:
                a = line.split()
                if line.startswith("ip address ") and len(a) == 4:
                    i.addr = IPv4Interface(f"{a[2]}/{a[3]}")
                elif line.startswith("ip access-group ") and a[-1] == "in":
                    i.acl = a[2]
                elif line.startswith("ip mtu ") and len(a) > 2:
                    tun["mtu"] = (_num(a[2], k), k)
                elif line.startswith("tunnel source ") and len(a) > 2:
                    tun["src"] = a[2]
                elif line.startswith("tunnel destination ") and len(a) > 2:
                    tun["dst"] = IPv4Address(a[2])
                elif line.startswith("tunnel protection ipsec profile ") and len(a) > 4:
                    tun["prof"] = a[4]
                elif line.startswith("crypto map "):
                    d.unread.append((line + " (crypto maps are not read, only tunnel interfaces)", k))
                elif line.startswith("vrf forwarding ") or (w[1].startswith("Tunnel") and not IOS_PLAIN_TUNNEL.match(line)):
                    d.unread.append((line, k))
            if "prof" in tun:
                tunnels.append(tun)
        elif head.startswith("ip route ") and len(w) > 4 and w[2] != "vrf":
            d.routes.append((IPv4Network(f"{w[2]}/{w[3]}"), w[4], n))
        elif head.startswith("ip route vrf "):
            d.unread.append((head + " (VRF routes are not followed)", n))
        elif head.startswith("ip host ") and len(w) == 4:
            d.hosts[w[2]] = w[3]
        elif head.startswith("ip access-list extended ") and len(w) > 3:
            entries = [(re.sub(r"^\d+ ", "", line), k) for k, line in kids if not re.match(r"(\d+ )?remark", line)]
            d.acls[w[3]] = entries
        elif head.startswith("line vty"):
            for k, line in kids:
                if line.startswith("transport input") and re.search(r"\b(telnet|all)\b", line):
                    d.clear_mgmt.append((line, k))
        elif head == "ip http server":
            d.clear_mgmt.append((head, n))
        elif w[0] == "crypto" and not re.match(r"crypto (pki certificate|key|ikev2 (dpd|keyring|nat))", head):
            d.unread.append((head, n))
    for t in tunnels:
        ip = ipsec.get(t["prof"])
        if not ip:
            d.warnings.append((f"{t['name']} uses ipsec profile {t['prof']}, which does not exist", t["line"]))
            continue
        pr = profiles.get(ip["ike"] or "", {})
        src = d.ifaces.get(t.get("src", ""))
        v = Vpn(t["name"], t["line"], peer=t.get("dst"), local_ip=src.addr.ip if src and src.addr else None,
                iface=t["name"], version=2 if ip["ike"] else 1)
        v.ike = [props[p] for _, p, _ in policy if p in props]
        v.esp = [sets[s] for s, _ in ip["sets"] if s in sets]
        v.pfs, v.pfs_line = ip["pfs"], ip["pfs_line"]
        v.esp_life = ip["life"] or global_life
        if pr:
            v.ike_life, v.auth_local, v.auth_remote, v.auth_line = pr["life"], pr["al"], pr["ar"], pr["aline"]
            v.local_id, v.remote_id = pr.get("lid"), pr.get("rid")
            own = [x for x in pr["tps"] if x[1] != "verify"]
            if own:
                v.cert, _, v.cert_line = own[0]
            v.trust = [(x[0], x[2]) for x in pr["tps"] if x[1] != "sign"]
        if "mtu" in t:
            v.mtu, v.mtu_line = t["mtu"]
        v.names = {"ike_policy": policies[0] if policies else "", "ike_profile": ip["ike"] or "",
                   "esp_profile": t["prof"], "tunnel": t["name"]}
        d.vpns.append(v)
    if tunnels and not policies:
        d.warnings.append(("No crypto ikev2 policy: the box offers its release's built-in defaults", tunnels[0]["line"]))
    return d


def expand(line: str) -> list[str]:
    """Junos writes several values as [ a b ]. One line per value is the same config."""
    m = re.match(r"(.*?)\[ (.+?) \]$", line.strip())
    return [m[1] + v for v in m[2].split()] if m else [line.strip()]


JUNOS_KNOWN = re.compile(
    r"(establish-tunnels|df-bit|vpn-monitor|dead-peer-detection|external-interface|description|bind-interface|"
    r"general-ikeid|nat-keepalive|protocol esp|mode main|certificate-id|ca-identity|enrollment|traceoptions)")


def _junos(text: str) -> Device:
    d = Device("junos")
    ike_prop: dict[str, Prop] = {}
    esp_prop: dict[str, Prop] = {}
    ike_pol: dict[str, dict] = {}
    esp_pol: dict[str, dict] = {}
    gws: dict[str, dict] = {}
    vpns: dict[str, dict] = {}
    groups: dict[str, list[tuple[str, int]]] = {}
    mtus: dict[str, tuple[int, int]] = {}
    for n, raw in enumerate(text.splitlines(), 1):
        for line in expand(raw):
            w = line.split()
            if len(w) < 3 or w[0] != "set":
                if line and not line.startswith("#"):
                    d.unread.append((line, n))
                continue
            path, last = " ".join(w[1:]), w[-1]
            if path.startswith("system host-name "):
                d.hostname = last
            elif path.startswith("system static-host-mapping ") and len(w) == 6:
                d.hosts[w[3]] = last
            elif re.match(r"system services (telnet|ftp|web-management http( |$))", path):
                d.clear_mgmt.append((line, n))
            elif w[1] == "interfaces" and "unit" in w[:-1]:
                name = f"{w[2]}.{w[w.index('unit') + 1]}"
                i = d.ifaces.setdefault(name, Iface(name, n))
                if len(w) == 9 and w[7] == "address":
                    i.addr, i.line = IPv4Interface(last), n
                elif len(w) == 9 and w[7] == "mtu":
                    mtus[name] = (_num(last, n), n)
            elif path.startswith("routing-options static route ") and len(w) == 7 and w[5] == "next-hop":
                d.routes.append((IPv4Network(w[4]), last, n))
            elif w[1:3] == ["security", "ike"] and len(w) > 5:
                _junos_ike(d, w, line, n, ike_prop, ike_pol, gws)
            elif w[1:3] == ["security", "ipsec"] and len(w) > 5:
                _junos_ipsec(d, w, line, n, esp_prop, esp_pol, vpns)
            elif w[1:4] == ["security", "pki", "ca-profile"] and len(w) > 5:
                t = d.trusts.setdefault(w[4], Trust(w[4], n, "strict"))
                if "revocation-check" in w:
                    rest = " ".join(w[w.index("revocation-check") + 1:])
                    if rest == "disable":
                        t.mode, t.line = "none", n
                    elif rest.startswith("crl disable on-download-failure"):
                        t.mode, t.line = "soft", n
                    elif rest.startswith("crl url "):
                        t.url, t.line = last, n
                    elif rest != "crl":
                        d.unread.append((line, n))
                elif not JUNOS_KNOWN.search(line):
                    d.unread.append((line, n))
            elif w[1:4] == ["security", "pki", "trusted-ca-group"] and len(w) == 7:
                groups.setdefault(w[4], []).append((last, n))
            elif w[1:4] == ["security", "zones", "security-zone"] and len(w) > 5:
                if w[5] == "interfaces" and len(w) > 6:
                    d.zone_of[w[6]] = w[4]
                if "host-inbound-traffic" in w:
                    key = w[6] if w[5] == "interfaces" else "zone " + w[4]
                    d.zones.setdefault(key, []).append((last, n))
            elif ("apply-groups" in w or w[1] == "groups"
                  or (w[1:3] in (["security", "ike"], ["security", "ipsec"], ["security", "pki"])
                      and not JUNOS_KNOWN.search(line))):
                d.unread.append((line, n))
    for name, vp in vpns.items():
        gw = gws.get(vp.get("gw", ""), {})
        pol = ike_pol.get(gw.get("policy", ""), {})
        ep = esp_pol.get(vp.get("policy", ""), {})
        v = Vpn(name, vp["line"], peer=gw.get("peer"), iface=vp.get("iface", ""), version=gw.get("version"))
        src = d.ifaces.get(gw.get("iface", ""))
        v.local_ip = src.addr.ip if src and src.addr else None
        v.ike = [ike_prop[p] for p in pol.get("props", []) if p in ike_prop]
        v.esp = [esp_prop[p] for p in ep.get("props", []) if p in esp_prop]
        v.pfs, v.pfs_line = ep.get("pfs", (None, vp["line"]))
        # The longest lifetime on offer is the one that can be used.
        v.ike_life = max((p.life or (28800, p.line) for p in v.ike), default=(28800, 0))
        v.esp_life = max((p.life or (3600, p.line) for p in v.esp), default=(3600, 0))
        auth = next((p for p in v.ike if p.auth), None)
        if auth:
            v.auth_local = v.auth_remote = auth.auth
            v.auth_line = auth.line
        v.local_id, v.remote_id = gw.get("lid"), gw.get("rid")
        v.cert, v.cert_line = pol.get("cert", (None, 0))
        kind, ref, line = pol.get("trust", ("all", "", 0))
        if kind == "trusted-ca-group":
            v.trust = groups.get(ref, [])
        elif kind == "ca-profile":
            v.trust = [(ref, line)]
        else:
            v.trust = [(t.label, t.line) for t in d.trusts.values()]
        if v.iface in mtus:
            v.mtu, v.mtu_line = mtus[v.iface]
        v.names = {"ike_policy": gw.get("policy", ""), "gateway": vp.get("gw", ""), "esp_policy": vp.get("policy", ""),
                   "trust_kind": kind, "trust_ref": ref}
        d.vpns.append(v)
    return d


JUNOS_ENC = {"aes-256-gcm": "aes-gcm-256", "aes-192-gcm": "aes-gcm-192", "aes-128-gcm": "aes-gcm-128",
             "aes-256-cbc": "aes-cbc-256", "aes-192-cbc": "aes-cbc-192", "aes-128-cbc": "aes-cbc-128"}


def _junos_hash(word: str) -> str:
    m = re.match(r"(hmac-)?sha-?(1|256|384|512)(-\d+)?$", word)
    return f"sha{m[2]}" if m else word


def _junos_ike(d, w, line, n, props, pols, gws):
    kind, name, key, last = w[3], w[4], w[5], w[-1]
    if kind == "proposal":
        p = props.setdefault(name, Prop(name, n))
        if key == "authentication-method":
            p.auth = "psk" if "pre-shared" in last else "ecdsa" if "ecdsa" in last else "rsa"
        elif key == "dh-group":
            p.dh = [_group(last, n)]
        elif key == "encryption-algorithm":
            p.enc = [JUNOS_ENC.get(last, last)]
        elif key == "authentication-algorithm":
            p.integ = [_junos_hash(last)]
            p.prf = list(p.integ)
        elif key == "lifetime-seconds":
            p.life = (_num(last, n), n)
        elif key != "description":
            d.unread.append((line, n))
    elif kind == "policy":
        p = pols.setdefault(name, {"props": []})
        if key == "proposals":
            p["props"].append(last)
        elif key == "certificate" and w[6:7] == ["local-certificate"]:
            p["cert"] = (last, n)
        elif key == "certificate" and w[6:7] == ["trusted-ca"] and len(w) == 9:
            p["trust"] = (w[7], w[8], n)
        elif not JUNOS_KNOWN.search(line):
            d.unread.append((line, n))
    elif kind == "gateway":
        g = gws.setdefault(name, {})
        if key == "ike-policy":
            g["policy"] = last
        elif key == "address":
            g["peer"] = IPv4Address(last)
        elif key == "external-interface":
            g["iface"] = last
        elif key == "version":
            g["version"] = 2 if last == "v2-only" else 1
        elif key == "local-identity":
            g["lid"] = last
        elif key == "remote-identity":
            g["rid"] = last
        elif not JUNOS_KNOWN.search(line):
            d.unread.append((line, n))


def _junos_ipsec(d, w, line, n, props, pols, vpns):
    kind, name, key, last = w[3], w[4], w[5], w[-1]
    if kind == "proposal":
        p = props.setdefault(name, Prop(name, n))
        if key == "encryption-algorithm":
            p.enc = [JUNOS_ENC.get(last, last)]
        elif key == "authentication-algorithm":
            p.integ = [_junos_hash(last)]
        elif key == "lifetime-seconds":
            p.life = (_num(last, n), n)
        elif not JUNOS_KNOWN.search(line):
            d.unread.append((line, n))
    elif kind == "policy":
        p = pols.setdefault(name, {"props": []})
        if key == "proposals":
            p["props"].append(last)
        elif key == "perfect-forward-secrecy":
            p["pfs"] = (_group(last, n), n)
        elif not JUNOS_KNOWN.search(line):
            d.unread.append((line, n))
    elif kind == "vpn":
        v = vpns.setdefault(name, {"line": n})
        if key == "bind-interface":
            v["iface"] = last
        elif key == "ike" and w[6:7] == ["gateway"]:
            v["gw"] = last
        elif key == "ike" and w[6:7] == ["ipsec-policy"]:
            v["policy"] = last
        elif not JUNOS_KNOWN.search(line):
            d.unread.append((line, n))
