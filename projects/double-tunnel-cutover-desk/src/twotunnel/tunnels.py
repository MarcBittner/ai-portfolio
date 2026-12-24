"""Which tunnel can come up, from which starting point, and what stops it."""
from dataclasses import dataclass, field
from datetime import date, datetime
from ipaddress import AddressValueError, IPv4Address
from urllib.parse import urlsplit

from . import pki
from .model import Device, InputError, Prop, Vpn
from .parse import parse

BOXES = ("A-outer", "A-inner", "B-inner", "B-outer")
GOOD_ENC = {"aes-gcm-256", "aes-cbc-256"}
GOOD_HASH = {"sha384", "sha512"}
GOOD_DH = {15, 16, 20}
IKE_PORTS = {"isakmp", "500", "non500-isakmp", "4500"}


def show(token: str) -> str:
    t = token.upper()
    return t.replace("SHA", "SHA-") if t.startswith("SHA") and "-" not in t else t


def suite(enc: str, integ: str | None, dh: int | None = None) -> str:
    parts = [show(enc)] + ([show(integ)] if integ else [])
    return " / ".join(parts + ([f"group {dh}"] if dh else []))


def approved(readable: str) -> bool:
    enc, digest, group = readable.lower().split(" / ")
    return enc in GOOD_ENC and digest.replace("-", "") in GOOD_HASH and int(group.split()[1]) in GOOD_DH


def _shared(a: list, b: list):
    return next((x for x in a if x in b), None)


def agree_ike(start: list[Prop], answer: list[Prop]) -> list[tuple[str, int, int]]:
    """Every suite both ends would accept, in the starter's order: (readable, line, line)."""
    out = []
    for p in start:
        for q in answer:
            enc, prf, dh = _shared(p.enc, q.enc), _shared(p.prf, q.prf), _shared(p.dh, q.dh)
            gcm = bool(enc and "gcm" in enc)
            integ = None if gcm else _shared(p.integ, q.integ)
            if enc and prf and dh and (gcm or integ):
                out.append((suite(enc, prf if gcm else integ, dh), p.line, q.line))
    return out


def agree_esp(start: list[Prop], answer: list[Prop]) -> list[tuple[str, str | None]]:
    out = []
    for p in start:
        for q in answer:
            enc = _shared(p.enc, q.enc)
            integ = None if enc and "gcm" in enc else _shared(p.integ, q.integ)
            if enc and ("gcm" in enc or integ):
                out.append((enc, integ))
    return out


def esp_size(inside: int, enc: str, integ: str | None, nat: bool = False) -> int:
    """Size on the wire of one tunnel-mode ESP packet that carries `inside` bytes of IPv4."""
    if "gcm" in enc:
        iv, block, tag = 8, 4, 16
    else:
        iv, block = 16, 16
        tag = {"sha384": 24, "sha512": 32, "sha256": 16}.get(integ or "", 12)
    padded = -(-(inside + 2) // block) * block
    return 20 + (8 if nat else 0) + 8 + iv + padded + tag


def inside_mtu(outside: int, enc: str, integ: str | None, nat: bool = False) -> int:
    n = outside
    while n > 0 and esp_size(n, enc, integ, nat) > outside:
        n -= 1
    return n


@dataclass
class Crl:
    box: str
    ca: bytes
    url: str | None
    carriers: frozenset[str] | None  # tunnels the download needs, None when no path exists
    why: str
    strict: bool
    ends: datetime | None


@dataclass
class Link:
    name: str
    vpns: dict[str, Vpn] = field(default_factory=dict)
    faults: list[str] = field(default_factory=list)
    fault_boxes: set[str] = field(default_factory=set)
    ike: list[str] = field(default_factory=list)
    esp: list[tuple[str, str | None]] = field(default_factory=list)
    carriers: set[str] = field(default_factory=set)
    bare: list[str] = field(default_factory=list)  # boxes whose traffic to the peer skips the outer tunnel
    crls: list[Crl] = field(default_factory=list)

    def fault(self, text: str) -> None:
        if text not in self.faults:
            self.faults.append(text)


class Lab:
    """One reading of the reader's four configs. Lives for one request."""

    def __init__(self, s: dict, memo: dict | None = None):
        self.memo = {} if memo is None else memo
        self.input = s
        self.limits = s["limits"]
        self.sites = s["sites"]
        try:
            self.now = pki.noon(date.fromisoformat(s["as_of"]))
        except ValueError:
            raise InputError("The check date must look like 2026-03-02") from None
        if not 2000 <= self.now.year <= 2100:
            raise InputError("The check date must be between 2000 and 2100")
        self.boxes: dict[str, Device] = {}
        self.stores: dict[str, pki.Store] = {}
        for k in BOXES:
            where = self.where(k)
            try:
                self.boxes[k] = self._once(("cfg", s["boxes"][k]["config"]), lambda t: parse(t[1]))
                self.stores[k] = self._once(("pem", s["boxes"][k]["pem"]), lambda t: pki.read_store(t[1]))
            except InputError as e:
                raise InputError(f"{where}: {e}") from None
        self.crls = self._once(("crl", s["crls"]), lambda t: pki.read_crls(t[1]))
        self.servers = {u.strip() for u in s["crl_servers"].splitlines() if u.strip()}
        self.links = {"outer": Link("outer"), "inner": Link("inner")}
        for link in self.links.values():
            self._pair(link)
        for link in self.links.values():
            if len(link.vpns) == 2:
                self._judge(link)

    def _once(self, key, make):
        if key not in self.memo:
            self.memo[key] = make(key)
        return self.memo[key]

    def where(self, box: str) -> str:
        return f"{self.sites[0 if box[0] == 'A' else 1]} {box[2:]} gateway"

    def name(self, box: str) -> str:
        return self.boxes[box].hostname

    # Finding the tunnels

    def _pair(self, link: Link) -> None:
        a, b = f"A-{link.name}", f"B-{link.name}"
        for me, other in ((a, b), (b, a)):
            v = next((v for v in self.boxes[me].vpns if v.peer and self.boxes[other].owns(v.peer)), None)
            if v:
                link.vpns[me] = v
            else:
                link.fault(f"{self.name(me)} has no tunnel that points at an address of {self.name(other)}")
                link.fault_boxes.add(me)

    def tunnel_at(self, box: str, iface: str) -> tuple[str, str] | None:
        """(link name, box at the other end) for a route that points into a tunnel interface."""
        for link in self.links.values():
            v = link.vpns.get(box)
            if v and v.iface == iface:
                return link.name, ("B" if box[0] == "A" else "A") + box[1:]
        return None

    def trace(self, box: str, dest: IPv4Address) -> tuple[set[str] | None, str]:
        """The tunnels a packet from this box crosses to reach dest, or None with the place it stops."""
        crossed: set[str] = set()
        for _ in range(8):
            d = self.boxes[box]
            if d.owns(dest):
                return crossed, ""
            tunnel_ifaces = {v.iface for v in d.vpns}
            near = [i.addr.network for i in d.ifaces.values()
                    if i.addr and i.name not in tunnel_ifaces and dest in i.addr.network]
            routes = [r for r in d.routes if dest in r[0]]
            best = max(routes, key=lambda r: r[0].prefixlen, default=None)
            if near and (not best or max(n.prefixlen for n in near) >= best[0].prefixlen):
                return crossed, ""
            if not best:
                return None, f"{d.hostname} has no route to {dest}"
            via = best[1]
            hop = self.tunnel_at(box, via)
            if hop:
                crossed.add(hop[0])
                box = hop[1]
                continue
            try:
                owner = next((k for k in BOXES if self.boxes[k].owns(IPv4Address(via))), None)
            except AddressValueError:
                return None, f"{d.hostname} sends {dest} to {via}, which is not a tunnel read here"
            if not owner or owner == box:
                return None, f"{d.hostname} sends {dest} to {via}, outside these four boxes"
            box = owner
        return None, f"the route to {dest} runs in a loop"

    # Judging one tunnel

    def _judge(self, link: Link) -> None:
        (a, va), (b, vb) = link.vpns.items()
        na, nb = self.name(a), self.name(b)
        for box, v in link.vpns.items():
            if v.version == 1:
                link.fault(f"{self.name(box)} uses IKEv1 for this tunnel")
        both = agree_ike(va.ike, vb.ike) + agree_ike(vb.ike, va.ike)
        link.ike = list(dict.fromkeys(x[0] for x in both))
        if not link.ike:
            link.fault(f"No IKE proposal in common between {na} and {nb}")
        link.esp = list(dict.fromkeys(agree_esp(va.esp, vb.esp) + agree_esp(vb.esp, va.esp)))
        if not link.esp:
            link.fault(f"No ESP proposal in common between {na} and {nb}")
        if va.pfs != vb.pfs:
            def g(x):
                return f"group {x}" if x else "no group"
            link.fault(f"Perfect forward secrecy differs ({na}: {g(va.pfs)}, {nb}: {g(vb.pfs)}). "
                       "The tunnel can come up and then fails at the first rekey")
        for me, other in ((a, b), (b, a)):
            v, w = link.vpns[me], link.vpns[other]
            if v.auth_local != w.auth_remote or not v.auth_local:
                link.fault(f"{self.name(other)} expects {w.auth_remote or 'no'} authentication, "
                           f"{self.name(me)} offers {v.auth_local or 'none'}")
            if w.remote_id and v.local_id != w.remote_id:
                link.fault(f"{self.name(other)} expects the peer name {w.remote_id}, "
                           f"{self.name(me)} sends {v.local_id or 'its address'}")
            self._black_filter(link, me, v)
            if v.auth_local in ("ecdsa", "rsa"):
                self._certificate(link, other, me)
        if link.name == "inner":
            for me, other in ((a, b), (b, a)):
                got, why = self.trace(me, link.vpns[me].peer)
                if got is None:
                    link.fault(f"{self.name(me)} cannot reach {self.name(other)}: {why}")
                else:
                    link.carriers |= got
                    if "outer" not in got:
                        link.bare.append(me)

    def _black_filter(self, link: Link, box: str, v: Vpn) -> None:
        d = self.boxes[box]
        iface = d.iface_with(v.local_ip)
        if not iface or not iface.acl or iface.acl not in d.acls:
            return
        for want, proto in (("IKE", "udp"), ("ESP", "esp")):
            if not acl_allows(d.acls[iface.acl], proto, v.peer, v.local_ip):
                link.fault(f"{d.hostname}: access list {iface.acl} does not let {want} in from {v.peer}")

    def _certificate(self, link: Link, checker: str, shower: str) -> None:
        """Checker decides whether to accept the certificate that shower presents."""
        c, s = self.name(checker), self.name(shower)
        v = link.vpns[shower]
        cert = self.stores[shower].local.get(v.cert or "")
        if not cert:
            link.fault(f"{s} has no certificate for the label {v.cert or '(none set)'}")
            return
        kind = pki.key_kind(cert)[0]
        if kind != v.auth_local:
            link.fault(f"{s} is set to {v.auth_local} authentication but its certificate key is {kind}")
        if not cert.not_valid_before_utc <= self.now <= cert.not_valid_after_utc:
            link.fault(f"The certificate of {s} is not valid on {self.now:%Y-%m-%d}")
        if v.local_id and v.local_id not in pki.names(cert):
            link.fault(f"The certificate of {s} does not carry the name {v.local_id}")
        ca = label = None
        for label, _ in link.vpns[checker].trust:
            candidate = self.stores[checker].ca.get(label)
            if candidate and self.signed(cert, candidate):
                ca = candidate
                break
        if ca is None:
            link.fault(f"{c} does not trust {pki.cn(cert.issuer)}, which issued the certificate of {s}")
            return
        if not ca.not_valid_before_utc <= self.now <= ca.not_valid_after_utc:
            link.fault(f"The CA certificate of {pki.cn(ca.subject)} is not valid on {self.now:%Y-%m-%d}")
        trust = self.boxes[checker].trusts.get(label)
        mode = trust.mode if trust else "none"
        if mode == "none":
            return
        strict = mode == "strict"
        crl = self._once(("newest", pki.ca_id(ca), self.now, self.input["crls"]),
                         lambda _: pki.crl_of(self.crls, ca, self.now))
        # An empty CRL has length zero, so it must be compared with None.
        if crl is not None and crl.get_revoked_certificate_by_serial_number(cert.serial_number):
            link.fault(f"The certificate of {s} is revoked")
        if strict and crl is None:
            link.fault(f"No CRL signed by {pki.cn(ca.subject)} was given, and {c} refuses peers without one")
        elif strict and crl.next_update_utc <= self.now:
            link.fault(f"The CRL of {pki.cn(ca.subject)} ran out on {crl.next_update_utc:%Y-%m-%d}")
        url = (trust.url if trust else None) or pki.cdp(cert)
        carriers, why = self._download(checker, url)
        link.crls.append(Crl(checker, pki.ca_id(ca), url, carriers, why, strict,
                              None if crl is None else crl.next_update_utc))

    def signed(self, cert, ca) -> bool:
        return self._once(("sig", cert.fingerprint(HASH), pki.ca_id(ca)), lambda _: pki.issued_by(cert, ca))

    def _download(self, box: str, url: str | None) -> tuple[frozenset[str] | None, str]:
        if not url:
            return None, "no CRL address is set"
        if url not in self.servers:
            return None, f"no server in the list offers {url}"
        host = urlsplit(url).hostname or ""
        host = self.boxes[box].hosts.get(host, host)
        try:
            got, why = self.trace(box, IPv4Address(host))
        except AddressValueError:
            return None, f"the name {host} is not known to {self.name(box)}"
        return (frozenset(got), "") if got is not None else (None, why)

    # States. `up` is the set of working tunnels, `cache` the (box, CA) pairs with a CRL in memory.

    def can(self, name: str, up: frozenset, cache: frozenset) -> bool:
        link = self.links[name]
        if link.faults or not link.carriers <= up:
            return False
        return all(not c.strict or (c.box, c.ca) in cache or (c.carriers is not None and c.carriers <= up)
                   for c in link.crls)

    def filled(self, up: frozenset, cache: frozenset) -> frozenset:
        got = {(c.box, c.ca) for link in self.links.values() for c in link.crls
               if c.carriers is not None and c.carriers <= up}
        return cache | got

    def settle(self, up: frozenset, cache: frozenset) -> tuple[frozenset, frozenset]:
        """The next rekey: tunnels that cannot hold drop, then tunnels that can come up do."""
        cache = self.filled(up, cache)
        while True:
            hold = frozenset(t for t in up if self.can(t, up, cache))
            if hold == up:
                break
            up = hold
        while True:
            grown = up | {t for t in self.links if self.can(t, up, cache)}
            if grown == up:
                return up, self.filled(up, cache)
            up = frozenset(grown)
            cache = self.filled(up, cache)

    def running_state(self) -> tuple[frozenset, frozenset]:
        return self.settle(frozenset(self.links), frozenset())

    def running(self) -> dict[str, bool]:
        return self.as_dict(self.running_state()[0])

    def as_dict(self, up: frozenset) -> dict[str, bool]:
        return {t: t in up for t in self.links}

    def cold(self, site: str) -> tuple[dict[str, bool], list[str]]:
        """Power returns at one site: its boxes hold no CRL, and both tunnels start from nothing."""
        cache = frozenset(x for x in self.running_state()[1] if x[0][0] != site)
        up, _ = self.settle(frozenset(), cache)
        events = [f"Power is back at {self.sites[site == 'B']}. Its two gateways hold no CRL. Both tunnels are down."]
        for t, link in self.links.items():
            if t in up:
                events.append(f"The {t} tunnel comes up.")
                continue
            events += link.faults
            missing = sorted(link.carriers - up)
            if missing:
                events.append(f"The {t} tunnel cannot start: it runs inside the {missing[0]} tunnel, which is down.")
            for c in link.crls:
                if not c.strict or (c.box, c.ca) in cache or (c.carriers is not None and c.carriers <= up):
                    continue
                if c.carriers is None:
                    events.append(f"{self.name(c.box)} cannot get the CRL: {c.why}.")
                else:
                    need = " and ".join(sorted(c.carriers - up))
                    events.append(f"{self.name(c.box)} asks for {c.url}. The way there goes through the {need} "
                                  f"tunnel, which is down. Without the CRL it refuses the peer, so the {t} tunnel "
                                  "stays down.")
        return self.as_dict(up), events

    def soonest_end(self) -> date | None:
        """The first day on which a CRL or certificate that a tunnel depends on has run out."""
        ends = [c.ends for link in self.links.values() for c in link.crls if c.strict and c.ends]
        for link in self.links.values():
            for box, v in link.vpns.items():
                cert = self.stores[box].local.get(v.cert or "")
                if cert:
                    ends.append(cert.not_valid_after_utc)
        return min(ends).date() if ends else None


HASH = pki.hashes.SHA256()


def _acl_addr(words: list[str], ip: IPv4Address) -> bool:
    if words[0] == "any":
        words.pop(0)
        return True
    if words[0] == "host":
        words.pop(0)
        return IPv4Address(words.pop(0)) == ip
    net, wildcard = int(IPv4Address(words.pop(0))), int(IPv4Address(words.pop(0)))
    return (int(ip) ^ net) & ~wildcard == 0


def acl_allows(entries: list[tuple[str, int]], proto: str, src: IPv4Address, dst: IPv4Address) -> bool:
    """First match wins, and no match means deny. Only the IKE and ESP questions are asked."""
    for text, _ in entries:
        w = text.split()
        try:
            action, p = w.pop(0), w.pop(0)
            if p not in ("ip", proto, "50" if proto == "esp" else "17"):
                continue
            if not _acl_addr(w, src):
                continue
            if w[:1] == ["eq"]:
                if w[1] not in IKE_PORTS:
                    continue
                w = w[2:]
            if not _acl_addr(w, dst):
                continue
            if w[:1] == ["eq"] and not IKE_PORTS & set(w[1:]):
                continue
            return action == "permit"
        except (IndexError, ValueError):
            continue
    return False
