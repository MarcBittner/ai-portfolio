"""Send one service through a network state, there and back, and say which config line decided at every hop."""

from __future__ import annotations

import itertools
from dataclasses import dataclass, field, replace
from ipaddress import IPv4Address

from .model import Acl, Device, Rule
from .network import Service
from .state import State

MAX_BRANCHES = 24
MAX_HOPS = 24


@dataclass(frozen=True)
class Packet:
    src: IPv4Address
    dst: IPv4Address
    proto: str
    sport: int
    dport: int
    size: int
    inner: Packet | None = None


@dataclass
class Hop:
    node: str
    why: str
    file: str = ""
    line: int = 0
    links: list[str] = field(default_factory=list)  # cables used to get to the next hop
    via: list[str] = field(default_factory=list)  # switches crossed on the way
    out: str = ""


@dataclass
class Failure:
    kind: str  # arp | mtu | acl | route | unannounced | tunnel | loop | unreachable
    node: str
    text: str
    file: str = ""
    line: int = 0
    data: dict = field(default_factory=dict)


@dataclass
class Session:
    device: str
    before: Packet
    after: Packet


@dataclass
class Outcome:
    hops: list[Hop]
    failure: Failure | None
    sessions: list[Session]
    packet: Packet | None = None

    @property
    def ok(self) -> bool:
        return self.failure is None


@dataclass
class Result:
    service: Service
    delivered: bool  # the request arrives
    answered: bool  # and the reply comes back
    there: Outcome
    back: Outcome | None
    failure: Failure | None
    direction: str = ""  # where it broke: "request" or "reply"

    @property
    def ok(self) -> bool:
        return not self.delivered if self.service.blocked else self.answered

    def nodes(self) -> set[str]:
        out = set()
        for o in (self.there, self.back):
            for h in o.hops if o else []:
                out.add(h.node)
                out.update(h.via)
        return out

    def cables(self) -> list[str]:
        return [c for o in (self.there, self.back) if o for h in o.hops for c in h.links]


def check(state: State, service: Service) -> Result:
    host = state.net.hosts[service.src]
    p = Packet(host.ip.ip, service.dst, service.proto, 50000, service.port, service.size)
    walker = Walker(state)
    there = walker.start(host.name, p, [])
    bad = next((o for o in there if not o.ok), None)
    if service.blocked:
        good = next((o for o in there if o.ok), None)
        first = good or there[0]
        return Result(service, good is not None, False, first, None, None if good else first.failure, "request")
    if bad:
        return Result(service, any(o.ok for o in there), False, bad, None, bad.failure, "request")
    for o in there:
        reply = _reverse(o.packet)
        back = walker.start(o.hops[-1].node, reply, o.sessions)
        wrong = next((b for b in back if not b.ok), None)
        if wrong:
            return Result(service, True, False, o, wrong, wrong.failure, "reply")
    return Result(service, True, True, there[0], walker.start(there[0].hops[-1].node, _reverse(there[0].packet),
                                                              there[0].sessions)[0], None)  # fmt: skip


def _reverse(p: Packet) -> Packet:
    return Packet(p.dst, p.src, p.proto, p.dport, p.sport, p.size)


class Walker:
    def __init__(self, state: State):
        self.s = state
        self.net = state.net
        self.branches = 0

    def start(self, name: str, p: Packet, sessions: list[Session]) -> list[Outcome]:
        self.branches = 0
        host = self.net.hosts.get(name)
        if host is None:
            f = Failure("unreachable", name, f"{p.src} is not a host that could answer")
            return [Outcome([Hop(name, "no host here")], f, sessions)]
        if host.internet:
            return self._internet(p, [Hop(name, f"{name} sends to {p.dst}")], sessions)
        hop = Hop(name, f"{name} sends to {p.dst}")
        nh = p.dst if p.dst in host.ip.network else host.gateway
        if nh is None:
            return self._fail([hop], sessions, Failure("route", name, f"{name} has no gateway"))
        if p.size > host.mtu:
            f = Failure("mtu", name, f"{name} has MTU {host.mtu}, the service needs {p.size}", data={"host": name})
            return self._fail([hop], sessions, f)
        return self._send(name, "nic", nh, p, [hop], sessions)

    @staticmethod
    def _fail(hops, sessions, failure) -> list[Outcome]:
        return [Outcome(hops, failure, sessions)]

    # ---- one layer 2 step

    def _send(self, node: str, iface: str, nh: IPv4Address, p: Packet, hops: list[Hop], sessions) -> list[Outcome]:
        s = self.s
        hop = hops[-1]
        hop.out = iface
        sid = s.l3.get((node, iface))
        target = s.owner.get((sid, nh)) if sid is not None else None
        if target is None or target == (node, iface):
            return self._fail(hops, sessions, self._no_answer(node, iface, nh))
        path, _ = s.l2_path(("l3", node, iface), ("l3", *target)) or ([], [])
        links = {ln.id: ln for ln in s.links}
        used: list[str] = []
        for a, b in itertools.pairwise(path):
            if a[0] == b[0] == "w":
                ln = links[a[1]]
                used.append(ln.id)
                hop.links += ln.cables
                if p.size > ln.mtu:
                    f = Failure("mtu", node, f"the circuit {self._cable(ln.cables[0])} carries {ln.mtu} byte packets at most, "
                                f"the service needs {p.size}", data={"carrier": ln.id})  # fmt: skip
                    return self._fail(hops, sessions, f)
            if b[0] == "br":
                hop.via.append(b[1])
            for x, y in ((a, b), (b, a)):
                if x[0] == "w" and y[0] == "br":
                    port = links[x[1]].far(links[x[1]].far(y[1])[0])[1]
                    i = s.dev(y[1]).ifaces[port]
                    if p.size + 18 > i.frame_max:
                        f = Failure("mtu", y[1], f"{y[1]} {port} drops frames above {i.frame_max} bytes without a word, "
                                    f"the service needs {p.size + 18}", s.dev(y[1]).file, i.mtu_line,
                                    {"jumbo": port})  # fmt: skip
                        return self._fail(hops, sessions, f)
        return self._arrive(target[0], target[1], nh, p, hops, sessions)

    def _cable(self, cid: str) -> str:
        c = next(c for c in self.net.cables if c.id == cid)
        return c.name or c.id

    def _no_answer(self, node: str, iface: str, nh: IPv4Address) -> Failure:
        """Nobody has the next hop. Is it gone, or is a VLAN missing on the way to it?"""
        s = self.s
        start = ("l3", node, iface)
        best = None
        for other in s.live_nodes():
            for i in s.dev(other).ifaces.values():
                if not i.ip or i.shut or not s.forwards(other) or (other, i.name) == (node, iface):
                    continue
                if i.ip.ip == nh or any(v.vip == nh for v in i.vrrp):
                    found = s.l2_path(start, ("l3", other, i.name), relaxed=True)
                    if found and found[1] and (best is None or len(found[1]) < len(best[1])):
                        best = (other, found[1])
        for h in (*self.net.hosts.values(), *self.net.providers.values()):
            if h.ip.ip == nh:
                found = s.l2_path(start, ("l3", h.name, "nic"), relaxed=True)
                if found and found[1]:
                    best = (h.name, found[1])
        where = "" if iface == "nic" else f" {iface}"
        if best:
            sw, port, vlan = best[1][0]
            i = s.dev(sw).ifaces[port]
            return Failure(
                "arp", node, f"{node}{where} gets no ARP answer for {nh}: {sw} {port} does not carry VLAN {vlan}",
                s.dev(sw).file, i.allowed_line or i.line, {"gaps": best[1]},
            )  # fmt: skip
        return Failure("arp", node, f"{node}{where} gets no ARP answer for {nh}: no working path to it is left")

    # ---- one layer 3 step

    def _arrive(self, node, iface, nh, p, hops, sessions) -> list[Outcome]:
        if node in self.net.hosts:
            h = self.net.hosts[node]
            if p.dst != h.ip.ip:
                return self._fail(hops, sessions, Failure("unreachable", node, f"{node} is not {p.dst}"))
            return [Outcome([*hops, Hop(node, f"{node} receives it")], None, sessions, p)]
        if node in self.net.providers:
            return self._internet(p, [*hops, Hop(node, f"{node} takes it to the Internet")], sessions)
        return self._route(node, iface, nh, p, hops, sessions)

    def _route(self, node, iface, nh, p, hops, sessions, decrypted=False) -> list[Outcome]:
        s, d = self.s, self.s.dev(node)
        if len(hops) > MAX_HOPS:
            text = f"{p.dst} goes round in circles: {hops[-2].node} and {hops[-1].node} send it to each other"
            return self._fail(hops, sessions, Failure("loop", node, text))
        hop = Hop(node, "", d.file)
        hops = [*hops, hop]
        notes: list[str] = []
        master = s.masters.get((s.l3.get((node, iface)), nh))
        if master and master[0] == node:
            notes.append(f"VRRP master for {nh} with priority {master[2]}")
        if d.failover:
            notes.append(f"{node.split('/')[1]} unit is active")

        if p.inner and p.dst in {i.ip.ip for i in d.ifaces.values() if i.ip}:
            return self._decrypt(node, d, iface, p, hops, sessions)

        ifc = d.ifaces.get(iface)
        known = None
        if d.vendor == "asa":
            known = next((x for x in sessions if x.device == d.name and _reverse(x.after) == replace(p, inner=None)), None)
            if known:
                back = _reverse(known.before)
                if back.dst != p.dst:
                    notes.append(f"existing session, {p.dst} is translated back to {back.dst}")
                else:
                    notes.append("existing session")
                p = replace(back, inner=p.inner)
        original = p
        if d.vendor == "asa" and not known:
            for n in d.nats:
                if n.kind == "static" and n.mapped_if in (ifc.nameif, "any") and self._mapped(d, n) == p.dst:
                    p = replace(p, dst=n.real[0].network_address)
                    notes.append(f"NAT {original.dst} to {p.dst} (line {n.line})")
                    break
        if not known and not decrypted:
            f = self._filter(node, d, ifc.acl_in, ifc.acl_in_line, p, "inbound", ifc.name)
            if isinstance(f, Failure):
                hop.why, hop.line = "; ".join([*notes, "dropped by a filter"]), f.line
                return self._fail(hops, sessions, f)
            if f:
                notes.append(f"permitted by '{f.text}' (line {f.line})")

        r = s.lookup(node, p.dst)
        dead = self._dead_gateway(node, d, p.dst, r)
        if dead:
            hop.why, hop.line = "; ".join([*notes, dead.text]), dead.line
            return self._fail(hops, sessions, dead)
        if r is None or r.discard:
            text = f"{node} has no route to {p.dst}" if r is None else f"{node} discards {r.prefix} on purpose"
            hop.why, hop.line = "; ".join([*notes, text]), r.line if r else 0
            return self._fail(hops, sessions, Failure("route", node, text, d.file, r.line if r else 0, {"dst": p.dst}))
        origin = f", {r.note}" if r.note else ""
        notes.append(f"{r.proto} route {r.prefix}{origin}")
        hop.line = r.line if r.proto not in ("ospf", "ospf-ext") else 0
        out: list[Outcome] = []
        for name, gw in r.hops:
            self.branches += 1
            if self.branches > MAX_BRANCHES:
                break
            branch = [*hops[:-1], replace(hop, links=[], via=[])]
            out += self._leave(node, d, ifc, name, gw or p.dst, p, original, known, decrypted, branch, sessions, list(notes))
        return out

    def _dead_gateway(self, node: str, d: Device, dst: IPv4Address, r) -> Failure | None:
        """The box owns the subnet, but its gateway interface is down because no port brings the VLAN."""
        s = self.s
        for i in d.ifaces.values():
            if not i.svi or not i.ip or i.shut or dst not in i.ip.network or s.iface_up(node, i.name):
                continue
            if r is not None and r.prefix.prefixlen >= i.ip.network.prefixlen:
                continue
            down = f"{node} {i.name} is down, no working port carries VLAN {i.svi}"
            host = next((h.name for h in self.net.hosts.values() if h.ip.ip == dst), None)
            found = s.l2_path(("br", node, i.svi), ("l3", host, "nic"), relaxed=True) if host else None
            if found and found[1]:
                sw, port, _ = found[1][0]
                o = s.dev(sw).ifaces[port]
                return Failure("arp", node, f"{down}: it is missing on {sw} {port}", s.dev(sw).file,
                               o.allowed_line or o.line, {"gaps": found[1]})  # fmt: skip
            return Failure("route", node, down, d.file, i.line, {"dst": dst})
        return None

    def _leave(self, node, d: Device, ifc, name, gw, p, original, known, decrypted, hops, sessions, notes) -> list[Outcome]:
        hop, egress = hops[-1], d.ifaces[name]
        hop.why = "; ".join(notes)

        def fail(f: Failure) -> list[Outcome]:
            hop.why = "; ".join([*notes, f.text])
            hop.line = f.line or hop.line
            return self._fail(hops, sessions, f)

        if d.vendor == "asa":
            if not known:
                uphill = ifc.level < egress.level or (ifc.level == egress.level and not d.same_level_ok)
                if uphill and not ifc.acl_in and not decrypted and ifc.name != name:
                    return fail(Failure("acl", node, f"{node} has no access list on {ifc.nameif}, so nothing may enter "
                                        f"{egress.nameif} from there", d.file, ifc.line))  # fmt: skip
                p, note = self._source_nat(d, ifc, egress, p)
                if note:
                    notes.append(note)
                sessions = [*sessions, Session(d.name, replace(original, inner=None), replace(p, inner=None))]
            entry = self._crypto_entry(d, egress, p)
            if entry:
                peer = next(iter(entry.peers), None)
                if peer is None:
                    return fail(Failure("tunnel", node, f"{node} has no VPN peer in crypto map {entry.seq}", d.file, entry.line))
                notes.append(f"encrypted to {peer} by crypto map entry {entry.seq} (line {entry.line})")
                r = self.s.lookup(node, peer)
                if r is None or not r.hops:
                    return fail(Failure("route", node, f"{node} has no route to VPN peer {peer}", d.file, 0, {"dst": peer}))
                # The firewall clamps TCP so that the encrypted packet still fits.
                p = Packet(egress.ip.ip, peer, "esp", 0, 0, min(p.size, 1500), inner=p)
                gw = r.hops[0][1] or peer
        if egress.acl_out:
            f = self._filter(node, d, egress.acl_out, egress.acl_out_line, p, "outbound", egress.name)
            if isinstance(f, Failure):
                return fail(f)
        if p.size > egress.ip_mtu:
            return fail(
                Failure(
                    "mtu", node, f"{node} {name} has MTU {egress.ip_mtu}, the service needs {p.size}. A ping still passes",
                    d.file, egress.mtu_line or egress.line, {"iface": name, "need": p.size},
                )
            )
        hop.why = "; ".join(notes)
        return self._send(node, name, gw, p, hops, sessions)

    def _filter(self, node, d: Device, name, line, p: Packet, way: str, iface: str) -> Failure | Rule | None:
        acl: Acl | None = d.acls.get(name) if name else None
        if acl is None:
            return None
        for r in acl.rules:
            if r.matches(p.src, p.dst, p.proto, p.dport, p.sport):
                if r.permit:
                    return r
                return Failure("acl", node, f"{node} drops it on {iface}: '{r.text}'", d.file, r.line,
                               {"acl": name, "iface": iface, "bound": line, "way": way})  # fmt: skip
        if acl.default_permit:
            return None
        return Failure("acl", node, f"{node} drops it on {iface}: no rule in {name} permits it", d.file, acl.line,
                       {"acl": name, "iface": iface, "bound": line, "way": way})  # fmt: skip

    @staticmethod
    def _mapped(d: Device, n) -> IPv4Address | None:
        if n.mapped:
            return n.mapped
        i = d.by_nameif(n.mapped_if)
        return i.ip.ip if i and i.ip else None

    def _source_nat(self, d: Device, ifc, egress, p: Packet) -> tuple[Packet, str]:
        for n in d.nats:
            if n.real_if not in (ifc.nameif, "any") or n.mapped_if not in (egress.nameif, "any"):
                continue
            if not any(p.src in x for x in n.real):
                continue
            if n.kind == "identity":
                if any(p.dst in x for x in n.peer):
                    return p, f"no translation for the VPN (line {n.line})"
                continue
            mapped = n.mapped or egress.ip.ip
            return replace(p, src=mapped), f"NAT {p.src} to {mapped} (line {n.line})"
        return p, ""

    # ---- IPsec

    @staticmethod
    def _crypto_entry(d: Device, egress, p: Packet):
        name = d.crypto_if.get(egress.nameif or "")
        for e in d.crypto if name and not p.inner else []:
            acl = d.acls.get(e.acl or "")
            if e.map_name != name or acl is None:
                continue
            for r in acl.rules:
                if r.matches(p.src, p.dst, p.proto, p.dport, p.sport):
                    if r.permit:
                        return e
                    break
        return None

    def _decrypt(self, node, d: Device, iface, p: Packet, hops, sessions) -> list[Outcome]:
        inner, hop = p.inner, hops[-1]
        problem = f"{node} has no crypto map entry for peer {p.src}"
        line = 0
        for e in d.crypto:
            if p.src not in e.peers or d.crypto_if.get(d.ifaces[iface].nameif or "") != e.map_name:
                continue
            line = e.line
            acl = d.acls.get(e.acl or "")
            if acl is None or not any(r.permit and r.matches(inner.dst, inner.src, "ip", 0) for r in acl.rules):
                problem = f"{node} access list {e.acl} does not mirror the other side for {inner.src} to {inner.dst}"
                continue
            other = next((x for x in self.net.devices.values()
                          if any(i.ip and i.ip.ip == p.src for i in x.ifaces.values())), None)  # fmt: skip
            theirs = {x for c in other.crypto if p.dst in c.peers for y in c.proposals if (x := other.proposals.get(y))} \
                if other else set()  # fmt: skip
            ours = {x for y in e.proposals if (x := d.proposals.get(y))}
            if not ours & theirs:
                problem = f"{node} and {other.name if other else p.src} have no IPsec proposal in common"
                continue
            hop.why, hop.line = f"decrypted, tunnel from {p.src}", e.line
            return self._route(node, iface, p.dst, inner, hops, sessions, decrypted=True)
        hop.why = problem
        return self._fail(hops, sessions, Failure("tunnel", node, problem, d.file, line))

    # ---- the Internet

    def _internet(self, p: Packet, hops: list[Hop], sessions) -> list[Outcome]:
        s = self.s
        if len(hops) > MAX_HOPS:
            return self._fail(hops, sessions, Failure("loop", hops[-1].node, f"{p.dst} goes round in circles"))
        for h in self.net.hosts.values():
            if h.internet and h.ip.ip == p.dst:
                return [Outcome([*hops, Hop(h.name, f"{h.name} receives it")], None, sessions, p)]
        for pr in self.net.providers.values():
            if p.dst in pr.ip.network and s.up(pr.name):
                hop = Hop(pr.name, f"{p.dst} is on the link of {pr.name}")
                chain = hops if hops[-1].node == pr.name else [*hops, hop]
                return self._send(pr.name, "nic", p.dst, p, chain, sessions)
        heard = [a for a in s.announced if p.dst in a[0]]
        if not heard:
            held = [w for w in s.withheld if p.dst in w[0]]
            text = f"no provider hears a route to {p.dst}"
            if held:
                prefix, provider, router = held[0]
                d = s.dev(router)
                text += f": {router} has {prefix} but does not announce it to {provider}"
                g = next(g for n, q, name in s.sessions if (n, q) == (router, provider) for g in [d.bgp[name]])
                lists = [x for e in g.exports for t in d.policies.get(e, []) if t.accept for x in t.prefix_lists]
                line = max((ln for x in lists for _, ln in d.prefix_lists.get(x, [])), default=g.line)
                return self._fail(hops, sessions, Failure("unannounced", router, text, d.file, line, {"dst": p.dst}))
            return self._fail(hops, sessions, Failure("unannounced", "Internet", text, data={"dst": p.dst}))
        longest = max(a[0].prefixlen for a in heard)
        heard = [a for a in heard if a[0].prefixlen == longest]
        shortest = min(a[3] for a in heard)
        out: list[Outcome] = []
        for prefix, provider, router, path, line in heard:
            if path != shortest:
                continue
            self.branches += 1
            if self.branches > MAX_BRANCHES:
                break
            d = s.dev(router)
            peer = self.net.providers[provider].ip.network
            nh = next((i.ip.ip for i in d.ifaces.values() if i.ip and i.ip.ip in peer), None)
            hop = Hop(provider, f"{provider} hears {prefix} from {router}", d.file, line)
            out += self._send(provider, "nic", nh, p, [*hops, hop], sessions) if nh else []
        return out or self._fail(hops, sessions, Failure("unannounced", "Internet", f"no route to {p.dst}"))

