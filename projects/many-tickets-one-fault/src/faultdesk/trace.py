"""Follows each device from its port to the services it needs and stops at the first thing that is broken."""
from collections import Counter, deque
from dataclasses import dataclass, field
from ipaddress import IPv4Address

from .evidence import OUTSIDE, Asset, Network
from .ios import Interface, Packet, Ref

CLIENT_PORT = 50000


@dataclass
class Cause:
    kind: str
    key: tuple
    info: dict = field(default_factory=dict)
    refs: list[Ref] = field(default_factory=list)


class Broken(Exception):
    def __init__(self, cause: Cause):
        self.cause = cause


@dataclass
class Step:
    stage: str
    text: str
    ok: bool = True


@dataclass
class Place:
    switch: str
    port: Interface
    vlan: int
    gateway: Interface | None = None
    ip: int | None = None


@dataclass
class Verdict:
    asset: Asset
    steps: list[Step]
    checks: list[tuple[str, bool, Cause | None]]
    causes: list[Cause]


def text(ip: int) -> str:
    return str(IPv4Address(ip))


class World:
    """One state of the network. `prior` keeps the addresses that devices already took in the state before."""

    def __init__(self, net: Network, prior: dict[str, int] | None = None):
        self.net = net
        self.router = net.switches[net.router]
        self.uplinks = {end for link in net.links for end in link}
        self.seen = {}
        for sw in net.switches.values():
            for vlan, mac, port in sw.macs:
                if (sw.name, port) not in self.uplinks and port in sw.interfaces and not port.startswith(("Vlan", "Po")):
                    self.seen.setdefault(mac, (sw.name, port, vlan))
        self.helpers = Counter(h for p in self.router.interfaces.values() for h in p.helpers)
        fixed = {a.static: a for a in net.assets.values() if a.static}
        self.fixed = fixed
        known = [h for h, _ in self.helpers.most_common() if h in fixed]
        self.server = known[0] if known else None
        self.homes: dict[str, Counter] = {}
        for a in net.assets.values():
            if at := self.place(a):
                self.homes.setdefault(a.type, Counter())[at.vlan] += 1
        self.assigned: dict[str, int] = {}
        self.attached: dict[str, tuple[Place | None, list[Step], Cause | None]] = {}
        order = [t.asset for t in net.tickets if t.asset in net.assets] + list(net.assets)
        early = [t for t in order if t in (prior or {})]
        for tag in dict.fromkeys(early + order):
            self.attach(tag)
        self.verdicts = {tag: self.judge(a) for tag, a in net.assets.items()}

    # Where a device is

    def place(self, a: Asset) -> Place | None:
        sw, port, vlan = self.seen.get(a.mac) or (a.switch, a.port, None)
        port = self.net.switches[sw].interfaces.get(port) if sw in self.net.switches else None
        if not port:
            return None
        if port.mode != "trunk":
            vlan = port.voice if "phone" in a.type and port.voice else port.access
        return Place(sw, port, vlan or port.native)

    def usual_vlan(self, a: Asset, at: Place) -> int | None:
        """The VLAN of this kind of device, when this one is the only one of its kind outside it."""
        homes = self.homes.get(a.type, Counter())
        vlan, count = homes.most_common(1)[0] if homes else (None, 0)
        return vlan if count >= 3 and homes[at.vlan] == 1 and vlan != at.vlan else None

    # Getting onto the network

    def attach(self, tag: str):
        if tag in self.attached:
            return self.attached[tag]
        a, steps = self.net.assets[tag], []
        at = self.place(a)
        cause = None
        try:
            if not at:
                raise Broken(Cause("unplaced", ("unplaced", tag), {"asset": tag}, [a.ref]))
            self.check_port(at, steps)
            self.check_vlan(at, steps)
            self.path(at.switch, self.router.name, at.vlan, steps)
            self.check_gateway(at, steps)
            self.address(a, at, steps)
        except Broken as b:
            cause = self.maybe_wrong_vlan(a, at, b.cause, steps)
        self.attached[tag] = at, steps, cause
        return self.attached[tag]

    def maybe_wrong_vlan(self, a, at, cause, steps) -> Cause:
        behind = ("vlan_missing", "trunk", "gateway", "acl", "relay", "scope", "scope_full")
        if not at or cause.kind not in behind or not (home := self.usual_vlan(a, at)):
            return cause
        if cause.kind in behind[:3] and self.svi(at.vlan):
            return cause
        del steps[1:]
        steps.append(Step("VLAN", f"{at.port.name} is in VLAN {at.vlan}. The other {self.homes[a.type][home]} devices of "
                                  f"type {a.type} are in VLAN {home}.", False))
        refs = [r for r in (at.port.ref("access"), at.port.ref("status"), a.ref) if r]
        return Cause("wrong_vlan", ("wrong_vlan", at.switch, at.port.name),
                     {"asset": a.tag, "switch": at.switch, "port": at.port.name, "vlan": at.vlan, "home": home,
                      "type": a.type, "others": self.homes[a.type][home]}, refs)

    def port_cause(self, sw: str, port: Interface) -> Cause:
        kind = "port_shutdown" if not port.admin else "err_disabled" if port.status == "err-disabled" else "port_down"
        reason = port.refs.get("reason")
        refs = [r for r in (port.ref("admin") if kind == "port_shutdown" else reason, port.ref("status")) if r]
        return Cause(kind, (kind, sw, port.name), {
            "switch": sw, "port": port.name, "status": port.status, "name": port.refs["description"].text
            if "description" in port.refs else "", "reason": reason.text.split()[-1] if reason else ""}, refs)

    def check_port(self, at: Place, steps):
        if not at.port.up:
            state = "shut down" if not at.port.admin else at.port.status
            steps.append(Step("Port", f"{at.switch} {at.port.name} is {state}.", False))
            raise Broken(self.port_cause(at.switch, at.port))
        steps.append(Step("Port", f"{at.switch} {at.port.name} is connected."))

    def vlan_name(self, vlan: int) -> str:
        name = next((s.vlan_names[vlan] for s in self.net.switches.values() if vlan in s.vlan_names), "")
        return f"VLAN {vlan} ({name})" if name else f"VLAN {vlan}"

    def check_vlan(self, at: Place, steps):
        self.vlan_on(at.switch, at.vlan, steps)
        steps.append(Step("VLAN", f"The port is in {self.vlan_name(at.vlan)}."))

    def vlan_on(self, sw: str, vlan: int, steps):
        if not self.net.switches[sw].knows(vlan):
            steps.append(Step("VLAN", f"VLAN {vlan} does not exist on {sw}.", False))
            raise Broken(Cause("vlan_missing", ("vlan_missing", sw, vlan), {"switch": sw, "vlan": vlan}))

    def svi(self, vlan: int) -> Interface | None:
        port = self.router.interfaces.get(f"Vlan{vlan}")
        return port if port and port.ip else None

    def check_gateway(self, at: Place, steps):
        gw = self.svi(at.vlan)
        if not gw or not gw.admin:
            what = "is shut down" if gw else "has no address"
            steps.append(Step("Gateway", f"Vlan{at.vlan} on {self.router.name} {what}.", False))
            refs = [r for r in ((gw.ref("admin"), gw.ref("ip")) if gw else ()) if r]
            raise Broken(Cause("gateway", ("gateway", at.vlan),
                               {"switch": self.router.name, "vlan": at.vlan, "shut": bool(gw)}, refs))
        at.gateway = gw
        steps.append(Step("Gateway", f"{gw.name} on {self.router.name} answers as {gw.ip[0]}."))

    # From switch to switch

    def link_cause(self, link, vlan: int) -> Cause | None:
        ends = [(s, self.net.switches[s].interfaces[p]) for s, p in link]
        down = [(s, p) for s, p in ends if not p.up]
        if down:
            # The far end of a port that was shut down only reports "notconnect".
            rank = {"port_shutdown": 0, "err_disabled": 1, "port_down": 2}
            return min((self.port_cause(s, p) for s, p in down), key=lambda c: rank[c.kind])
        logical = [(s, p, self.net.switches[s].config_of(p)) for s, p in ends]
        missing = {(s, c.name, vlan) for s, _, c in logical if not c.carries(vlan)}
        untagged = {vlan == (c.native if c.mode == "trunk" else c.access) for _, _, c in logical}
        if not missing and len(untagged) == 1:
            return None
        refs = [c.ref("allowed") if c.mode == "trunk" else c.ref("access", "status") for s, _, c in
                sorted(logical, key=lambda x: (x[0], x[2].name, vlan) not in missing)]
        plain = all(c.mode == "trunk" for _, _, c in logical) and missing
        return Cause("trunk", ("trunk", link), {"missing": missing, "ends": [(s, c.name) for s, _, c in logical],
                                                "plain": bool(plain), "vlans": {vlan}}, [r for r in refs if r])

    def path(self, a: str, b: str, vlan: int, steps):
        def search(ok):
            came, queue = {a: None}, deque([a])
            while queue:
                here = queue.popleft()
                if here == b:
                    out = []
                    while came[here]:
                        link, here = came[here]
                        out.append((link, here))
                    return out[::-1]
                for link in self.net.links:
                    for (s, _), (t, _) in (link, link[::-1]):
                        if s == here and t not in came and ok(link, t):
                            came[t] = link, here
                            queue.append(t)
            return None

        if a == b:
            return
        way = search(lambda link, far: not self.link_cause(link, vlan) and self.net.switches[far].knows(vlan))
        broken = way is None
        way = way if way is not None else search(lambda *_: True)
        if way is None:
            steps.append(Step("Uplink", f"The logs show no link from {a} to {b}.", False))
            raise Broken(Cause("unlinked", ("unlinked", a), {"switch": a, "router": b}))
        for link, near in way:
            (s, p), (t, q) = link if link[0][0] == near else link[::-1]
            cause = self.link_cause(link, vlan) if broken else None
            words = f"{s} {p} to {t} {q}"
            if not cause:
                steps.append(Step("Uplink", f"{words} carries VLAN {vlan}."))
                if broken:
                    self.vlan_on(t, vlan, steps)
                continue
            if cause.kind == "trunk":
                at = " and ".join(f"{x} {y}" for x, y, _ in sorted(cause.info["missing"]))
                why = f"VLAN {vlan} is not allowed on {at}" if at else f"the two ends do not agree on how VLAN {vlan} is tagged"
            else:
                why = f"{cause.info['switch']} {cause.info['port']} is {cause.info['status']}"
            steps.append(Step("Uplink", f"{words}: {why}.", False))
            raise Broken(cause)

    # Getting an address

    def address(self, a: Asset, at: Place, steps):
        gw, net = at.gateway, at.gateway.network
        if a.static:
            if IPv4Address(a.static) not in net:
                steps.append(Step("Address", f"The fixed address {a.static} does not belong to {net}.", False))
                raise Broken(Cause("address", ("address", a.tag), {"asset": a.tag, "ip": a.static, "network": str(net),
                                                                  "vlan": at.vlan}, [a.ref]))
            at.ip = int(IPv4Address(a.static))
            steps.append(Step("Address", f"Fixed address {a.static}."))
            return
        scope = next((s for s in self.net.scopes if IPv4Address(gw.ip[0]) in s.network), None)
        lease = next((x for x in self.net.leases if x.mac == a.mac and x.current and scope and x.scope == scope.id), None)
        if lease:
            at.ip = lease.ip
            steps.append(Step("Address", f"Holds a lease for {text(at.ip)}."))
            return
        self.relay(at, steps)
        if not self.net.scopes:
            at.ip = int(net.network_address) + 2
            steps.append(Step("Address", "A relay is set. The scope was not supplied, so an address is assumed."))
            return
        if not scope or not scope.active:
            what = f"The scope {scope.id} is not active." if scope else f"No scope covers {net}."
            steps.append(Step("Address", what, False))
            raise Broken(Cause("scope", ("scope", str(net)), {"network": str(net), "scope": scope, "vlan": at.vlan},
                               [scope.ref] if scope and scope.ref else []))
        used = {x.ip for x in self.net.leases if x.current} | set(self.assigned.values())
        free = next((ip for ip in range(scope.start, scope.end + 1) if ip not in used), None)
        if free is None:
            held = sum(x.current and scope.start <= x.ip <= scope.end for x in self.net.leases)
            steps.append(Step("Address", f"Asked for an address, but all {scope.size} in scope {scope.name or scope.id} "
                                         f"are taken.", False))
            raise Broken(Cause("scope_full", ("scope_full", scope.id), {"scope": scope, "vlan": at.vlan, "held": held},
                               [scope.ref] if scope.ref else []))
        at.ip = self.assigned[a.tag] = free
        steps.append(Step("Address", f"Would get {text(free)} from scope {scope.name or scope.id}."))

    def relay(self, at: Place, steps):
        gw = at.gateway
        if self.server and IPv4Address(self.server) in gw.network:
            return
        good = [h for h in gw.helpers if h in self.fixed]
        if not good:
            what = f"relays to {gw.helpers[0]}, which no known server has" if gw.helpers else "has no DHCP relay"
            steps.append(Step("Address", f"{gw.name} {what}.", False))
            raise Broken(Cause("relay", ("relay", at.vlan), {"switch": self.router.name, "vlan": at.vlan,
                                                            "helpers": gw.helpers, "server": self.server},
                               [r for r in (gw.ref("helpers", "ip"),) if r]))
        self.acl(gw, "in", Packet.of("udp", "0.0.0.0", 68, "255.255.255.255", 67), steps, "The DHCP request")
        helper = self.fixed[good[0]].tag
        if helper not in self.attached and self.net.assets[helper].static:
            self.attach(helper)
        if helper in self.attached and (cause := self.attached[helper][2]):
            steps.append(Step("Address", f"The DHCP server {helper} can not be reached.", False))
            raise Broken(cause)

    # Reaching a service

    def acl(self, port: Interface, side: str, p: Packet, steps, what: str, answer=False):
        name = getattr(port, f"acl_{side}")
        acl = self.router.acls.get(name) if name else None
        if not acl or not acl.entries:
            return
        hit = acl.first(p)
        if hit and hit.action == "permit":
            steps.append(Step("Access list", f"{what} passes {name}, entry {hit.seq}."))
            return
        line = f"entry {hit.seq}" if hit else "the hidden deny at its end"
        steps.append(Step("Access list", f"{what} is stopped by {name}, {line}.", False))
        later = next((e for e in acl.entries if hit and e.seq > hit.seq and e.action == "permit" and e.matches(p)), None)
        refs = [hit.ref if hit else None, later.ref if later else None, port.ref(f"acl_{side}")]
        raise Broken(Cause("acl", ("acl", name, hit.seq if hit else 0), {
            "acl": name, "seq": hit.seq if hit else None, "port": port.name, "side": side, "switch": self.router.name,
            "flows": {(p, later.seq if later else None)}, "answer": answer}, [r for r in refs if r]))

    def egress(self, ip: int) -> tuple[Interface, int] | None:
        """The interface towards an address, and the address of the next hop."""
        for port in self.router.interfaces.values():
            if port.ip and port.admin and IPv4Address(ip) in port.network:
                return port, ip
        best = None
        for net, mask, hop in self.router.routes:
            m = int(IPv4Address(mask))
            if ip & m == int(IPv4Address(net)) and (best is None or m > best[0]):
                best = m, int(IPv4Address(hop))
        if best:
            for port in self.router.interfaces.values():
                if port.ip and port.admin and IPv4Address(best[1]) in port.network:
                    return port, best[1]
        return None

    def reach(self, source: str, target: str, proto: str, dport: int, steps: list[Step]):
        ends = []
        for tag in (source, target):
            if tag == "internet":
                ends.append(None)
                continue
            at, _, cause = self.attach(tag)
            if cause:
                steps.append(Step("Destination" if tag == target else "Source", f"{tag} is off the network.", False))
                raise Broken(cause)
            ends.append(at)
        src, dst = ends
        if dst and src.vlan == dst.vlan:
            return
        there = dst.ip if dst else int(IPv4Address(OUTSIDE))
        out = (dst.gateway, dst.ip) if dst else self.egress(there)
        if not out or (self.net.routed and not self.router.routing):
            steps.append(Step("Route", f"{self.router.name} has no route to {target}.", False))
            raise Broken(Cause("route", ("route",), {"switch": self.router.name, "target": target},
                               list(self.router.refs.values())[:1]))
        hop = self.fixed.get(text(out[1]))
        if not dst and hop and (cause := self.attach(hop.tag)[2]):
            steps.append(Step("Route", f"The next hop {hop.tag} is off the network.", False))
            raise Broken(cause)
        name = f"{proto.upper()} {dport}"
        go = Packet(proto, src.ip, CLIENT_PORT, there, dport)
        back = Packet(proto, there, dport, src.ip, CLIENT_PORT, True)
        self.acl(src.gateway, "in", go, steps, name)
        self.acl(out[0], "out", go, steps, name)
        self.acl(out[0], "in", back, steps, f"The answer to {name}", True)
        self.acl(src.gateway, "out", back, steps, f"The answer to {name}", True)

    def judge(self, a: Asset) -> Verdict:
        _, steps, cause = self.attach(a.tag)
        steps, checks, causes = list(steps), [], [cause] if cause else []
        for c in self.net.checks:
            # A check with a kind of device on one side is about those devices, not about the server.
            to_kind = c.target != "internet" and c.target not in self.net.assets
            if not c.allow or not (c.target == a.type if to_kind else c.source in (a.tag, a.type)):
                continue
            if cause:
                checks.append((c.name, False, cause))
                continue
            source, target = (c.source, a.tag) if to_kind else (a.tag, c.target)
            walk = []
            try:
                self.reach(source, target, c.proto, c.port, walk)
                checks.append((c.name, True, None))
                steps.append(Step(c.name, f"{source} reaches {target} on {c.proto.upper()} {c.port}."))
            except Broken as b:
                found = self.maybe_wrong_vlan(a, self.attached[a.tag][0], b.cause, steps)
                checks.append((c.name, False, found))
                causes.append(found)
                if found.kind != "wrong_vlan":
                    steps.append(Step(c.name, walk[-1].text, False))
        return Verdict(a, steps, checks, causes)

    # Paths that must stay closed

    def open_path(self, source: str, target: str, proto: str, dport: int) -> bool:
        """Whether the rules alone would let this through. A device that is offline today still counts."""
        def end(tag):
            at = self.place(self.net.assets[tag])
            gw = at and self.svi(at.vlan)
            if not gw:
                return None
            ip = self.attached[tag][0].ip or int(gw.network.network_address) + 2
            return at.vlan, gw, ip

        src = end(source)
        dst = end(target) if target != "internet" else (None, *(self.egress(int(IPv4Address(OUTSIDE))) or (None, None)))
        if not src or not dst or not dst[1]:
            return False
        if src[0] == dst[0]:
            return True
        there = dst[2] if target != "internet" else int(IPv4Address(OUTSIDE))
        p = Packet(proto, src[2], CLIENT_PORT, there, dport)
        try:
            self.acl(src[1], "in", p, [], "")
            self.acl(dst[1], "out", p, [], "")
        except Broken:
            return False
        return True

    def policy(self) -> list[dict]:
        out = []
        for c in self.net.checks:
            if c.allow:
                continue
            many = [t for t, a in self.net.assets.items() if a.type == c.source] or [c.source]
            targets = [t for t, a in self.net.assets.items() if a.type == c.target] or [c.target]
            pairs = [(s, t) for s in many for t in targets]
            out.append({"check": c.name, "total": len(pairs), "to": c.target, "port": f"{c.proto.upper()} {c.port}",
                        "open": [s if len(targets) == 1 else t for s, t in pairs
                                 if self.open_path(s, t, c.proto, c.port)]})
        return out

    def managed(self) -> set[str]:
        """The other switches that still answer on their own management address."""
        out = set()
        for sw in self.net.switches.values():
            for port in sw.interfaces.values():
                if sw is self.router or not port.name.startswith("Vlan") or not port.ip or not port.admin:
                    continue
                vlan = int(port.name[4:])
                gw = self.svi(vlan)
                try:
                    self.path(sw.name, self.router.name, vlan, [])
                except Broken:
                    continue
                if gw and gw.admin:
                    out.add(sw.name)
        return out
