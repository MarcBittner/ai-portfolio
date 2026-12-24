"""The registration rules, checked on the solution as a whole. Requirement numbers appear only where they could be confirmed."""
from datetime import timedelta

from . import pki
from .model import Prop
from .parse import VENDORS
from .tunnels import BOXES, GOOD_DH, GOOD_ENC, GOOD_HASH, IKE_PORTS, Lab, inside_mtu, show

CP = "CSfC Multi-Site Connectivity package"
KM = "CSfC Key Management annex"
CONTROL_PROTO = {"icmp", "1", "ospf", "89", "eigrp", "88"}
CONTROL_PORTS = {"bgp", "179", "bootps", "67", "bootpc", "68"}


def weak_parts(p: Prop, esp: bool) -> list[str]:
    bad = [show(e) for e in p.enc if e not in GOOD_ENC]
    gcm_only = bool(p.enc) and all("gcm" in e for e in p.enc)
    if not gcm_only:
        bad += [show(i) for i in p.integ if i not in GOOD_HASH]
    if not esp:
        bad += [show(i) for i in p.prf if i not in GOOD_HASH and i not in p.integ]
        bad += [f"group {g}" for g in p.dh if g not in GOOD_DH]
    return bad


def incomplete(p: Prop, esp: bool) -> bool:
    gcm = bool(p.enc) and all("gcm" in e for e in p.enc)
    return not p.enc or (not gcm and not p.integ) or (not esp and not (p.dh and p.prf))


class _Rule:
    def __init__(self, id_: str, title: str, ref: str, how: str, expect: str):
        self.out = {"id": id_, "title": title, "ref": ref, "how": how, "expect": expect, "findings": []}
        self.worst = "pass"

    def add(self, status: str, box: str | None, line: int, text: str) -> None:
        self.out["findings"].append({"status": status, "box": box, "line": line, "text": text})
        if status == "fail" or self.worst == "pass":
            self.worst = status

    def done(self) -> dict:
        return self.out | {"status": self.worst}


def layer_cas(lab: Lab) -> dict[str, dict[str, bytes]]:
    """For each tunnel: which CA key issued each gateway's certificate, among all CA certificates given."""
    cas = {pki.ca_id(ca): ca for st in lab.stores.values() for ca in st.ca.values()}
    out: dict[str, dict[str, bytes]] = {"outer": {}, "inner": {}}
    for name, link in lab.links.items():
        for box, v in link.vpns.items():
            cert = lab.stores[box].local.get(v.cert or "")
            if cert:
                out[name][box] = next((k for k, ca in cas.items() if lab.signed(cert, ca)), b"")
    return out


def wrong_layer(lab: Lab) -> tuple[list[str], dict[str, bytes]]:
    """Gateways whose certificate comes from the other tunnel's CA, and the CA that belongs to each tunnel."""
    by = layer_cas(lab)
    home: dict[str, bytes] = {}
    for name, other in (("outer", "inner"), ("inner", "outer")):
        mine, theirs = list(by[name].values()), set(by[other].values())
        own = [c for c in mine if c and c not in theirs]
        if own:
            home[name] = own[0]
        elif mine and mine[0] and len(set(mine)) == 1 and set(mine) != theirs:
            home[name] = mine[0]
    wrong = [box for name in by for box, c in by[name].items()
             if c in by["inner" if name == "outer" else "outer"].values() and home.get(name, c) != c]
    return wrong, home


def check(lab: Lab) -> list[dict]:
    rules = [_offers(lab), _cas(lab), _trust(lab), _certs(lab), _crl(lab), _cold(lab), _life(lab), _auth(lab),
             _path(lab), _black(lab), _mgmt(lab), _makers(lab), _mtu(lab), _unread(lab)]
    return [r.done() for r in rules]


def _links(lab: Lab):
    for name, link in lab.links.items():
        for box, v in link.vpns.items():
            yield name, link, box, v


def _offers(lab: Lab) -> _Rule:
    r = _Rule("offers", "Gateways offer only the approved suite", f"{CP}, MSC-VG-1",
              "show crypto ikev2 proposal; show crypto ipsec transform-set; "
              "show configuration security ike | display set",
              "Every IKE and ESP proposal is AES-256, SHA-384 or stronger, and group 15, 16 or 20")
    for name, link, box, v in _links(lab):
        for kind, props, esp in (("IKE", v.ike, False), ("ESP", v.esp, True)):
            if not props:
                r.add("check", box, v.line, f"No {kind} proposal could be read for the {name} tunnel")
            for p in props:
                bad = weak_parts(p, esp)
                if bad:
                    r.add("fail", box, p.line, f"{kind} proposal {p.name} still offers {', '.join(bad)}")
                elif incomplete(p, esp):
                    r.add("check", box, p.line, f"{kind} proposal {p.name} leaves a value to the release's default")
        if v.pfs and v.pfs not in GOOD_DH:
            r.add("fail", box, v.pfs_line, f"Rekey uses group {v.pfs}")
        elif not v.pfs:
            r.add("check", box, v.pfs_line, "Rekey runs without a fresh key exchange (no perfect forward secrecy)")
    return r


def _cas(lab: Lab) -> _Rule:
    r = _Rule("cas", "Inner and outer certificates come from separate CAs", CP,
              "show crypto pki certificates; show security pki local-certificate detail",
              "The CA that issues outer gateway certificates issues no inner one")
    by = layer_cas(lab)
    shared = (set(by["outer"].values()) & set(by["inner"].values())) - {b""}
    wrong, _ = wrong_layer(lab)
    for box in wrong:
        v = lab.links[box[2:]].vpns[box]
        cert = lab.stores[box].local[v.cert]
        r.add("fail", box, v.cert_line, f"This {box[2:]} gateway shows a certificate from {pki.cn(cert.issuer)}, "
              f"the CA of the other tunnel. One broken CA would open both layers")
    if shared and not wrong:
        box = "A-inner"
        r.add("fail", box, lab.links["inner"].vpns[box].cert_line if box in lab.links["inner"].vpns else 0,
              "One CA issues for both tunnels")
    for name, group in by.items():
        for box, ca in group.items():
            if not ca:
                r.add("check", box, lab.links[name].vpns[box].cert_line, "No CA certificate given that issued this one")
    return r


def foreign_trust(lab: Lab) -> list[tuple[str, str, int]]:
    """(box, label, line) for every CA a gateway accepts that belongs to the other tunnel."""
    _, home = wrong_layer(lab)
    out = []
    for name, _, box, v in _links(lab):
        other = home.get("inner" if name == "outer" else "outer")
        for label, line in v.trust:
            ca = lab.stores[box].ca.get(label)
            if ca and other and pki.ca_id(ca) == other and home.get(name) != other:
                out.append((box, label, line))
    return out


def _trust(lab: Lab) -> _Rule:
    r = _Rule("trust", "Each gateway accepts only its own tunnel's CA", CP,
              "show running-config | section ikev2 profile; show configuration security pki trusted-ca-group",
              "The inner gateways do not accept the outer CA, and the other way round")
    for box, label, line in foreign_trust(lab):
        r.add("fail", box, line, f"Accepts peers from {pki.cn(lab.stores[box].ca[label].subject)}, "
              "the CA of the other tunnel")
    for _, _, box, v in _links(lab):
        for label, line in v.trust:
            if label not in lab.stores[box].ca:
                r.add("check", box, line, f"The CA certificate for {label} was not given")
    return r


def _certs(lab: Lab) -> _Rule:
    r = _Rule("certs", "Certificates use approved keys and are in date", KM,
              "show crypto pki certificates verbose; show security pki local-certificate detail",
              "EC P-384 or RSA 3072 and up, signed with SHA-384 or stronger, 30 days or more left")
    for _, _, box, v in _links(lab):
        cert = lab.stores[box].local.get(v.cert or "")
        if not cert:
            r.add("check", box, v.cert_line, f"No certificate was given for {v.cert or 'this tunnel'}")
            continue
        _, size, good = pki.key_kind(cert)
        if not good:
            r.add("fail", box, v.cert_line, f"The certificate key is {size}")
        name, strong = pki.strong_hash(cert)
        if not strong:
            r.add("fail", box, v.cert_line, f"The certificate is signed with {name.upper()}")
        if cert.issuer == cert.subject:
            r.add("fail", box, v.cert_line, "The gateway uses a self-signed certificate")
        left = cert.not_valid_after_utc - lab.now
        if left < timedelta(0) or cert.not_valid_before_utc > lab.now:
            r.add("fail", box, v.cert_line, "The certificate is not valid on the check date")
        elif left < timedelta(days=30):
            r.add("check", box, v.cert_line, f"The certificate ends in {left.days} days")
    return r


def _crl(lab: Lab) -> _Rule:
    days = lab.limits["crl_days"]
    r = _Rule("crl", "Revocation is enforced with a current CRL", f"{KM} v2.1, KM-CR-9",
              "show crypto pki crls; show security pki crl detail",
              f"Strict checking, and each CRL is in date and covers {days} days at most")
    for name, link, box, v in _links(lab):
        for label, _ in v.trust:
            t = lab.boxes[box].trusts.get(label)
            if t and t.mode == "none":
                r.add("fail", box, t.line, f"{label}: revocation is not checked, a revoked peer is let in")
            elif t and t.mode == "soft":
                r.add("fail", box, t.line, f"{label}: when the CRL cannot be fetched, any peer is let in")
        for f in link.faults:
            if "CRL" in f and box[0] == "A":
                r.add("fail", None, 0, f"{f} ({name} tunnel)")
    seen = {pki.ca_id(ca): ca for st in lab.stores.values() for ca in st.ca.values()}
    for ca in seen.values():
        crl = pki.crl_of(lab.crls, ca, lab.now)
        if crl is not None:
            span = crl.next_update_utc - crl.last_update_utc
            if span > timedelta(days=days):
                r.add("fail", None, 0, f"The CRL of {pki.cn(ca.subject)} covers {span.days} days")
            left = crl.next_update_utc - lab.now
            if timedelta(0) < left <= timedelta(days=3):
                r.add("check", None, 0, f"The CRL of {pki.cn(ca.subject)} runs out in {left.days} days")
    return r


def _cold(lab: Lab) -> _Rule:
    r = _Rule("cold", "Both tunnels come back after a power cut at either site", "Operating practice",
              "Lab test: power off both gateways at one site, clear stored CRLs, power on",
              "Outer then inner tunnel come up with nobody on site")
    for site in "AB":
        state, _ = lab.cold(site)
        if all(state.values()):
            continue
        blocked = [(c, t) for t, link in lab.links.items() for c in link.crls
                   if c.strict and c.box[0] == site and (c.carriers is None or c.carriers)]
        for c, t in blocked:
            trust = next((lab.boxes[c.box].trusts[lb].line for lb, _ in lab.links[t].vpns[c.box].trust
                          if lb in lab.boxes[c.box].trusts), 0)
            why = c.why if c.carriers is None else f"it is fetched through the {' and '.join(sorted(c.carriers))} tunnel"
            r.add("fail", c.box, trust, f"After a power cut at {lab.sites[site == 'B']} the {t} tunnel waits for a "
                  f"CRL it cannot get: {why}")
        if not blocked:
            r.add("fail", None, 0, f"A power cut at {lab.sites[site == 'B']} is final: "
                  + "; ".join(f for link in lab.links.values() for f in link.faults[:1]))
    return r


def _life(lab: Lab) -> _Rule:
    ike, esp = lab.limits["ike_hours"], lab.limits["esp_hours"]
    r = _Rule("life", f"Keys live {ike} h (IKE) and {esp} h (ESP) at most", f"{CP} v1.3.0, MSC-VG-13 and MSC-VG-14",
              "show crypto ikev2 sa detailed; show crypto ipsec sa; show security ipsec security-associations detail",
              f"IKE {ike * 3600} seconds or less, ESP {esp * 3600} seconds or less")
    for _, _, box, v in _links(lab):
        for kind, (sec, line), limit in (("IKE", v.ike_life, ike), ("ESP", v.esp_life, esp)):
            if sec > limit * 3600:
                r.add("fail", box, line, f"{kind} keys live {sec / 3600:g} hours")
    return r


def _auth(lab: Lab) -> _Rule:
    r = _Rule("auth", "IKEv2 with device certificates, no shared keys", f"{CP} v1.1, MSC-VG-6",
              "show crypto ikev2 sa detailed; show security ike security-associations detail",
              "IKEv2, certificate authentication in both directions")
    for _, _, box, v in _links(lab):
        if v.version == 1:
            r.add("fail", box, v.line, "This tunnel uses or allows IKEv1")
        elif v.version is None:
            r.add("check", box, v.line, "The IKE version is not set, so the release decides")
        if "psk" in (v.auth_local, v.auth_remote):
            r.add("fail", box, v.auth_line, "This tunnel uses a pre-shared key")
        elif not (v.auth_local and v.auth_remote):
            r.add("check", box, v.auth_line, "No authentication method could be read")
    return r


def _path(lab: Lab) -> _Rule:
    r = _Rule("path", "The inner tunnel always rides inside the outer one", CP,
              "show ip route; show route; traceroute between the inner gateways",
              "The route to the inner peer points into the outer tunnel at both sites")
    link = lab.links["inner"]
    for box in link.bare:
        r.add("fail", box, link.vpns[box].line, "Traffic to the inner peer skips the outer tunnel: one layer of "
              "encryption only")
    for name, one in lab.links.items():
        for f in one.faults:
            if "cannot reach" in f or "no tunnel that points" in f:
                r.add("fail", next(iter(one.fault_boxes), None), 0, f"{f} ({name} tunnel)")
    return r


def _black(lab: Lab) -> _Rule:
    r = _Rule("black", "Only IKE, ESP and named control traffic enter from the Black network",
              f"{CP} v1.3.0, MSC-PF-3",
              "show ip access-lists; show configuration security zones", "Every other packet is dropped. Check the outbound direction by hand: this tool reads inbound")
    for box, v in lab.links["outer"].vpns.items():
        d = lab.boxes[box]
        iface = d.iface_with(v.local_ip)
        if not iface:
            r.add("check", box, v.line, "The Black interface could not be found")
        elif d.vendor == "junos":
            seen = d.zones.get(iface.name, []) or d.zones.get("zone " + d.zone_of.get(iface.name, ""), [])
            for service, line in seen:
                if service != "ike":
                    r.add("fail", box, line, f"The Black interface answers {service}")
            if not seen:
                r.add("check", box, iface.line, "No host-inbound-traffic found for the Black interface")
        elif iface.acl and iface.acl not in d.acls:
            r.add("check", box, iface.line, f"{iface.name} uses access list {iface.acl}, which is not in this text as an "
                  "extended named list")
        elif not iface.acl:
            r.add("fail", box, iface.line, f"{iface.name} has no inbound access list")
        else:
            for text, line in d.acls[iface.acl]:
                w = text.split()
                if w[0] != "permit":
                    continue
                # Every word after the last "eq" must be an IKE port: "eq 500 any" limits only the source.
                ports = {x for x in text.rpartition(" eq ")[2].split() if x != "log"} if " eq " in text else set()
                ike = w[1:2] in (["udp"], ["17"]) and ports and ports <= IKE_PORTS
                control = w[1:2] and w[1] in CONTROL_PROTO or (w[1:2] in (["tcp"], ["udp"]) and ports and ports <= CONTROL_PORTS)
                if control:
                    r.add("check", box, line, f"Lets in control traffic. Is it needed and in your design? {text}")
                elif not ike and w[1:2] not in (["esp"], ["50"]):
                    r.add("fail", box, line, f"Lets in more than IKE and ESP: {text}")
    return r


def _mgmt(lab: Lab) -> _Rule:
    r = _Rule("mgmt", "No clear-text management", "Operating practice",
              "show running-config | include telnet|http; show configuration system services",
              "SSH or TLS only")
    for box in BOXES:
        for text, line in lab.boxes[box].clear_mgmt:
            r.add("fail", box, line, f"Clear-text management is on: {text}")
    return r


def _makers(lab: Lab) -> _Rule:
    r = _Rule("makers", "Inner and outer gateways do not share a crypto library", CP,
              "Compare the components list entries of both products",
              "Different manufacturers, or libraries that were validated independently")
    for i, site in enumerate("AB"):
        a, b = lab.boxes[f"{site}-outer"].vendor, lab.boxes[f"{site}-inner"].vendor
        if a == b:
            r.add("check", f"{site}-inner", 1, f"Both gateways at {lab.sites[i]} run {VENDORS[a]}. This needs proof "
                  "of independently validated libraries")
    return r


def best_inside(lab: Lab, name: str, outside: int, nat: bool) -> int | None:
    esp = lab.links[name].esp
    return min(inside_mtu(outside, e, i, nat) for e, i in esp) if esp else None


def _mtu(lab: Lab) -> _Rule:
    r = _Rule("mtu", "Full-size packets fit through both layers", "Operating practice",
              "ping with df-bit set, at the tunnel MTU and one byte above",
              "The largest inner packet leaves the outer gateway in one piece")
    black, nat = lab.limits["black_mtu"], lab.limits["nat"]
    outer, inner = lab.links["outer"], lab.links["inner"]
    fit = best_inside(lab, "outer", black, nat)
    for box, v in outer.vpns.items():
        if v.mtu is None:
            r.add("check", box, v.line, "No MTU is set on the outer tunnel interface")
        elif fit is not None and v.mtu > fit:
            r.add("fail", box, v.mtu_line, f"Tunnel MTU {v.mtu} is more than the {fit} bytes that fit in {black}")
    for box, v in inner.vpns.items():
        carrier = outer.vpns.get(box[0] + "-outer")
        room = carrier.mtu if carrier else None
        need = best_inside(lab, "inner", room, False) if room else None
        if v.mtu is None:
            r.add("check", box, v.line, "No MTU is set on the inner tunnel interface")
        elif need is not None and v.mtu > need:
            r.add("fail", box, v.mtu_line, f"Tunnel MTU {v.mtu}: a full packet no longer fits the outer tunnel's "
                  f"{room} bytes once encrypted. {need} fits. Pings pass, large transfers hang")
    return r


def _unread(lab: Lab) -> _Rule:
    r = _Rule("unread", "Tunnel and certificate lines were understood", "This tool",
              "Read the listed lines yourself", "No IKE, IPsec, tunnel or certificate line left out of the check")
    for box in BOXES:
        lines = lab.boxes[box].warnings + lab.boxes[box].unread
        for text, line in lines[:20]:
            r.add("check", box, line, f"Not read: {text[:160]}")
        if len(lines) > 20:
            r.add("check", box, lines[20][1], f"Not read: {len(lines) - 20} more lines, starting here")
    return r
