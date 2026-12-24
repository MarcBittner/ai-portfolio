"""The network with some boxes switched off: links, spanning tree, VRRP, firewall failover and routes."""

from __future__ import annotations

import heapq
import time
from collections import defaultdict, deque
from dataclasses import dataclass, field
from ipaddress import IPv4Address, IPv4Network

from .model import Device, Iface, InputError, Term, speed_mbps
from .network import Network

DEFAULT = IPv4Network("0.0.0.0/0")
# Administrative distance: direct, static, OSPF internal, OSPF external, eBGP, iBGP.
DISTANCE = {
    "junos": {"direct": 0, "static": 5, "ospf": 10, "ospf-ext": 150, "bgp": 170, "ibgp": 170},
    "huawei": {"direct": 0, "static": 60, "ospf": 10, "ospf-ext": 150, "bgp": 255, "ibgp": 255},
    "asa": {"direct": 0, "static": 1, "ospf": 110, "ospf-ext": 110, "bgp": 20, "ibgp": 200},
}
OVERLOAD = 65535
MAX_PATHS = 16  # equal-cost next hops kept per route


def in_time(until: float | None) -> None:
    if until is not None and time.monotonic() > until:
        raise InputError("this network takes too long to rehearse here; try fewer windows, services or interfaces")


@dataclass
class Link:
    """A cable, or the bundle of cables LACP agreed on."""

    id: str
    a: tuple[str, str]
    b: tuple[str, str]
    cables: list[str]
    mtu: int
    up: bool = True

    def far(self, node: str) -> tuple[str, str]:
        return self.b if self.a[0] == node else self.a


@dataclass
class Route:
    prefix: IPv4Network
    proto: str
    distance: int
    metric: int = 0
    hops: list[tuple[str, IPv4Address | None]] = field(default_factory=list)  # (egress interface, next hop)
    line: int = 0
    note: str = ""
    discard: bool = False


@dataclass
class BgpRoute:
    prefix: IPv4Network
    nexthop: IPv4Address
    local_pref: int
    as_path: int
    external: bool
    source: str
    line: int


class State:
    def __init__(self, net: Network, down=(), active: dict[str, str] | None = None, until: float | None = None):
        self.net = net
        self.until = until
        self.down = frozenset(down)
        self.forced = active or {}
        self.notes: list[str] = []
        self.links: list[Link] = []
        self.by_port: dict[tuple[str, str], Link] = {}
        self.bundle_faults: list[str] = []
        self._cables()
        self._interest()
        self._stp()
        self._graph()
        self._failover()
        self._vrrp()
        self._owners()
        self._routes()

    # ---- small helpers

    def dev(self, node: str) -> Device:
        return self.net.devices[self.net.nodes[node]]

    def up(self, node: str) -> bool:
        return node not in self.down

    def live_nodes(self) -> list[str]:
        return [n for n in self.net.nodes if self.up(n)]

    def forwards(self, node: str) -> bool:
        """False for the standby unit of a firewall pair: it has the config but carries nothing."""
        d = self.dev(node)
        return self.up(node) and (not d.failover or self.active[d.name] == node)

    # ---- physical links and bundles

    def _cables(self) -> None:
        singles, members = [], defaultdict(list)
        for c in self.net.cables:
            alive = c.name not in self.down and self.up(c.a[0]) and self.up(c.b[0])
            aggs = []
            for node, port in (c.a, c.b):
                agg = None
                if node in self.net.nodes:
                    i = self.dev(node).ifaces[port]
                    agg = i.member_of
                    parent = self.dev(node).ifaces.get(agg) if agg else None
                    alive = alive and not i.shut and not (parent and parent.shut)
                aggs.append(agg)
            if not alive:
                continue
            if not any(aggs):
                singles.append(Link(c.id, c.a, c.b, [c.id], c.mtu))
                continue
            ends = tuple((n, agg or p) for (n, p), agg in zip((c.a, c.b), aggs, strict=True))
            modes = [self._lacp(n, a) for (n, _), a in zip((c.a, c.b), aggs, strict=True)]
            if modes[0] != modes[1]:
                self.bundle_faults.append(f"{c.id}: LACP runs on one side only, so the port stays out of the bundle")
                continue
            members[ends].append(c)
        # A bundle talks to one partner: if its members end on two boxes, only the larger group forwards.
        best: dict[tuple[str, str], int] = {}
        for ends, cs in members.items():
            for e in ends:
                best[e] = max(best.get(e, 0), len(cs))
        taken: set[tuple[str, str]] = set()
        for ends, cs in sorted(members.items(), key=lambda x: (-len(x[1]), x[0])):
            if any(e in taken for e in ends) or any(len(cs) < best[e] for e in ends):
                self.bundle_faults.append(f"{cs[0].id}: a bundle can only have one partner, this member is left out")
                continue
            need = max(self._min_links(*e) for e in ends)
            if len(cs) < need:
                self.bundle_faults.append(f"{ends[0][0]} {ends[0][1]}: {len(cs)} member up, {need} needed")
                continue
            taken.update(ends)
            singles.append(Link(" + ".join(c.id for c in cs), ends[0], ends[1], [c.id for c in cs], cs[0].mtu))
        self.links = singles
        # A host with two network cards uses the first one that has a link.
        for h in self.net.hosts:
            mine = sorted((ln for ln in self.links if h in (ln.a[0], ln.b[0])), key=lambda x: x.far(x.far(h)[0])[1])
            for spare in mine[1:]:
                spare.up = False
        self.links = [ln for ln in self.links if ln.up]
        for ln in self.links:
            self.by_port[ln.a] = self.by_port[ln.b] = ln

    def _lacp(self, node: str, agg: str | None) -> bool:
        if agg is None:
            return False
        i = self.dev(node).ifaces.get(agg)
        return bool(i and i.lacp)

    def _min_links(self, node: str, port: str) -> int:
        if node not in self.net.nodes or port not in self.dev(node).ifaces:
            return 1
        return self.dev(node).ifaces[port].min_links

    # ---- switching

    def _interest(self) -> None:
        """VLANs somebody lives in. Walking all 4094 of a wide-open trunk would only cost time."""
        out = set()
        for d in self.net.devices.values():
            for i in d.ifaces.values():
                if i.svi:
                    out.add(i.svi)
                if i.tag:
                    out.add(i.tag)
                if i.l2 and i.member_of is None:
                    out.add(i.pvid)
        self.vlans = out

    def _switchport(self, node: str, port: str) -> Iface | None:
        if node not in self.net.nodes:
            return None
        i = self.dev(node).ifaces.get(port)
        return i if i is not None and i.l2 else None

    def _stp(self) -> None:
        self.stp_blocked: set[tuple[str, str]] = set()
        self.root_port: dict[str, tuple[str, str]] = {}
        self.stp_root: dict[str, str] = {}
        switches = [n for n in self.live_nodes() if self.dev(n).is_switch]
        self.trunks = [
            ln for ln in self.links if self._switchport(*ln.a) is not None and self._switchport(*ln.b) is not None
        ]
        talking = [ln for ln in self.trunks if self._stp_on(ln.a) and self._stp_on(ln.b)]
        neighbours = defaultdict(list)
        for ln in talking:
            neighbours[ln.a[0]].append(ln)
            neighbours[ln.b[0]].append(ln)
        bridge = {n: (self.dev(n).stp_priority, n) for n in switches}
        todo = set(switches)
        while todo:
            root = min(todo, key=lambda n: bridge[n])
            dist = {root: 0}
            heap: list[tuple] = [(0, bridge[root], root)]
            done: set[str] = set()
            while heap:
                cost, _, n = heapq.heappop(heap)
                if n in done:
                    continue
                done.add(n)
                for ln in neighbours[n]:
                    far, port = ln.far(n)
                    c = cost + self._stp_cost(far, port, ln)
                    if far not in done and c <= dist.get(far, c):
                        dist[far] = c
                        heapq.heappush(heap, (c, bridge[n], far))
            for n in done:
                self.stp_root[n] = root
                if n == root:
                    continue
                options = []
                for ln in neighbours[n]:
                    far, port = ln.far(n)
                    mine = ln.far(far)
                    cost = dist[far] + self._stp_cost(n, mine[1], ln)
                    options.append((cost, bridge[far], port, mine))
                self.root_port[n] = min(options)[3]
            todo -= done
        for ln in talking:
            if self.root_port.get(ln.a[0]) == ln.a or self.root_port.get(ln.b[0]) == ln.b:
                continue
            # Neither end uses this link towards the root, so the end further from the root blocks.
            self.stp_blocked.add(max((ln.a, ln.b), key=lambda e: bridge[e[0]]))
        self.loops = self._find_loops()

    def _stp_on(self, end: tuple[str, str]) -> bool:
        i = self._switchport(*end)
        return not self.dev(end[0]).stp_off and i is not None and not i.stp_off

    def _stp_cost(self, node: str, port: str, ln: Link) -> int:
        i = self.dev(node).ifaces[port]
        if i.stp_cost:
            return i.stp_cost
        member = next((c for c in self.net.cables if c.id == ln.cables[0]), None)
        speed = speed_mbps(member.a[1] if member and member.a[0] == node else member.b[1] if member else port)
        return max(1, 20_000_000 // (speed * len(ln.cables)))

    def _find_loops(self) -> list[str]:
        found = []
        for vlan in sorted(self.vlans):
            parent: dict[str, str] = {}

            def top(x, parent=parent):
                while parent.setdefault(x, x) != x:
                    x = parent[x]
                return x

            for ln in self.trunks:
                if ln.a in self.stp_blocked or ln.b in self.stp_blocked:
                    continue
                if not (self._port_passes(ln.a, vlan) and self._port_passes(ln.b, vlan)):
                    continue
                a, b = top(ln.a[0]), top(ln.b[0])
                if a == b:
                    found.append(f"VLAN {vlan} has a switching loop through {ln.a[0]} {ln.a[1]}; spanning tree is off")
                parent[a] = b
        return found[:3]

    def _port_passes(self, end: tuple[str, str], vlan: int) -> bool:
        i = self._switchport(*end)
        return i is not None and i.carries(vlan) and vlan in self.dev(end[0]).vlans

    def _graph(self) -> None:
        """Vertices: ("br", switch, vlan), ("w", link id, node, tag) and ("l3", node, interface)."""
        self.edges: dict[tuple, list[tuple]] = defaultdict(list)
        # Links a VLAN could use if the trunk allowed it: vertex -> (vertex, (node, port, vlan)).
        self.gaps: dict[tuple, list[tuple]] = defaultdict(list)

        def join(a, b):
            self.edges[a].append(b)
            self.edges[b].append(a)

        for ln in self.links:
            tags = set()
            for node, port in (ln.a, ln.b):
                sw = self._switchport(node, port)
                if sw is not None:
                    if (node, port) in self.stp_blocked:
                        continue
                    for vlan in self.vlans:
                        tag = sw.tag_for(vlan)
                        wire, br = ("w", ln.id, node, tag), ("br", node, vlan)
                        if sw.carries(vlan) and vlan in self.dev(node).vlans:
                            join(wire, br)
                            tags.add(tag)
                        elif sw.trunk:
                            self.gaps[wire].append((br, (node, port, vlan)))
                            self.gaps[br].append((wire, (node, port, vlan)))
                            tags.add(tag)
                elif node in self.net.nodes:
                    d = self.dev(node)
                    for i in d.ifaces.values():
                        if (i.name == port or i.parent == port) and i.ip and not i.shut:
                            join(("w", ln.id, node, i.tag), ("l3", node, i.name))
                            tags.add(i.tag)
                else:
                    join(("w", ln.id, node, 0), ("l3", node, "nic"))
                    tags.add(0)
            for tag in tags:
                join(("w", ln.id, ln.a[0], tag), ("w", ln.id, ln.b[0], tag))
        for node in self.live_nodes():
            for i in self.dev(node).ifaces.values():
                if i.svi and i.ip and not i.shut and i.svi in self.dev(node).vlans:
                    join(("l3", node, i.name), ("br", node, i.svi))
        self.segment: dict[tuple, int] = {}
        for start in list(self.edges):
            if start in self.segment:
                continue
            sid = len(self.segment)
            queue = deque([start])
            self.segment[start] = sid
            while queue:
                for nxt in self.edges[queue.popleft()]:
                    # A routed interface ends the segment, it does not bridge it.
                    if nxt not in self.segment:
                        self.segment[nxt] = sid
                        queue.append(nxt)

    def iface_up(self, node: str, name: str) -> bool:
        if not self.up(node):
            return False
        i = self.dev(node).ifaces.get(name)
        if i is None or i.shut:
            return False
        if name.lower().startswith("lo"):
            return True
        if i.svi:
            return any(
                self._port_passes(ln.a if ln.a[0] == node else ln.b, i.svi)
                and (ln.a if ln.a[0] == node else ln.b) not in self.stp_blocked
                for ln in self.links
                if node in (ln.a[0], ln.b[0]) and self._switchport(*(ln.a if ln.a[0] == node else ln.b))
            )
        port = i.parent or name
        if (node, port) in self.by_port:
            return True
        # A member port counts as up when its cable is.
        return any(f"{node}:{port}" in cid.split(" -- ") for ln in self.links for cid in ln.cables)

    def l2_path(self, start: tuple, goal: tuple, relaxed: bool = False) -> tuple[list[tuple], list[tuple]] | None:
        """Vertices from start to goal and, when relaxed, the trunk entries that were missing on the way."""
        heap: list[tuple] = [(0, 0, 0, start)]
        prev: dict[tuple, tuple] = {start: (None, None)}
        best = {start: (0, 0)}
        count = 0
        while heap:
            missing, steps, _, v = heapq.heappop(heap)
            if v == goal:
                path, gaps = [], []
                while v is not None:
                    path.append(v)
                    before, gap = prev[v]
                    if gap:
                        gaps.append(gap)
                    v = before
                return path[::-1], gaps[::-1]
            if best[v] < (missing, steps):
                continue
            if v[0] == "l3" and v != start:
                continue
            nxt = [(n, None) for n in self.edges.get(v, [])]
            if relaxed:
                nxt += self.gaps.get(v, [])
            for n, gap in nxt:
                cost = (missing + (1 if gap else 0), steps + 1)
                if n not in best or cost < best[n]:
                    best[n], prev[n] = cost, (v, gap)
                    count += 1
                    heapq.heappush(heap, (*cost, count, n))
        return None

    # ---- first-hop redundancy

    def _failover(self) -> None:
        """Which unit of each firewall pair forwards."""
        self.active: dict[str, str] = {}
        self.stuck: dict[str, list[str]] = {}
        for d in self.net.devices.values():
            if not d.failover:
                continue
            units = [f"{d.name}/primary", f"{d.name}/secondary"]
            alive = [u for u in units if self.up(u)] or units[:1]
            failed = {
                u: [i.nameif for i in d.ifaces.values() if i.nameif and i.ip and not self.iface_up(u, i.name)]
                for u in units
            }
            choice = self.forced.get(d.name, alive[0])
            if choice not in alive:
                choice = alive[0]
            other = next((u for u in alive if u != choice), None)
            if other:
                watched = {u: [n for n in failed[u] if self._monitored(d, n)] for u in units}
                if len(watched[choice]) > len(watched[other]):
                    choice = other
                elif len(failed[choice]) > len(failed[other]):
                    self.stuck[d.name] = [n for n in failed[choice] if n not in d.monitored]
            self.active[d.name] = choice

    @staticmethod
    def _monitored(d: Device, nameif: str) -> bool:
        # Physical interfaces are monitored out of the box, subinterfaces only when the config says so.
        i = d.by_nameif(nameif)
        return nameif in d.monitored or (i is not None and i.parent is None)

    def _vrrp(self) -> None:
        groups = defaultdict(list)
        for node in self.live_nodes():
            for i in self.dev(node).ifaces.values():
                if not i.vrrp or not i.ip or not self.iface_up(node, i.name):
                    continue
                sid = self.segment.get(("l3", node, i.name))
                for v in i.vrrp:
                    if v.vip is None:
                        continue
                    lost = sum(cost for name, cost in v.tracks if not self.iface_up(node, name))
                    prio = 255 if v.vip == i.ip.ip else max(1, v.priority - lost)
                    groups[(sid, v.vrid, v.vip)].append((prio, i.ip.ip, node, i.name, v))
        self.masters: dict[tuple[int, IPv4Address], tuple] = {}
        split = defaultdict(list)
        for (sid, _, vip), members in groups.items():
            prio, _, node, name, v = max(members, key=lambda m: m[:2])
            self.masters[(sid, vip)] = (node, name, prio, v)
            split[vip].append(node)
        for vip, nodes in split.items():
            if len(nodes) > 1:
                self.notes.append(f"{' and '.join(sorted(nodes))} are both VRRP master for {vip}: they cannot hear each other")

    def _owners(self) -> None:
        """Who answers ARP for an address in a segment."""
        self.owner: dict[tuple[int, IPv4Address], tuple[str, str]] = {}
        self.l3: dict[tuple[str, str], int] = {}
        for node in self.live_nodes():
            d = self.dev(node)
            for i in d.ifaces.values():
                sid = self.segment.get(("l3", node, i.name))
                if not i.ip or sid is None or not self.iface_up(node, i.name):
                    continue
                self.l3[(node, i.name)] = sid
                if self.forwards(node):
                    self.owner[(sid, i.ip.ip)] = (node, i.name)
                    # Proxy ARP: the firewall answers for addresses it translates to.
                    for n in d.nats:
                        if n.mapped and n.mapped_if == i.nameif and n.mapped in i.ip.network:
                            self.owner.setdefault((sid, n.mapped), (node, i.name))
                elif i.standby:
                    self.owner[(sid, i.standby)] = (node, i.name)
        for (sid, vip), (node, name, _, _) in self.masters.items():
            self.owner[(sid, vip)] = (node, name)
        for group in (self.net.hosts, self.net.providers):
            for h in group.values():
                sid = self.segment.get(("l3", h.name, "nic"))
                if sid is not None and self.up(h.name):
                    self.l3[(h.name, "nic")] = sid
                    self.owner[(sid, h.ip.ip)] = (h.name, "nic")

    # ---- routing

    def lookup(self, node: str, dst: IPv4Address) -> Route | None:
        best = None
        for r in self.rib[node].values():
            if dst in r.prefix and (best is None or r.prefix.prefixlen > best.prefix.prefixlen):
                best = r
        return best

    def _routes(self) -> None:
        nodes = [n for n in self.live_nodes() if self.forwards(n)]
        self.rib: dict[str, dict[IPv4Network, Route]] = {n: {} for n in nodes}
        self.bgp_in: dict[str, list[BgpRoute]] = {n: [] for n in nodes}
        self.sessions: list[tuple[str, str, str]] = []
        self._ospf_graph(nodes)
        before = None
        for _ in range(12):
            in_time(self.until)
            new = {n: self._rib_of(n) for n in nodes}
            self.rib = new
            self._bgp(nodes)
            after = {n: {p: (r.proto, r.metric, tuple(r.hops)) for p, r in rib.items()} for n, rib in new.items()}
            if after == before:
                break
            before = after
        self._announce()

    def _install(self, rib: dict, r: Route) -> None:
        old = rib.get(r.prefix)
        if old is None or (r.distance, r.metric) < (old.distance, old.metric):
            rib[r.prefix] = r

    def _rib_of(self, node: str) -> dict[IPv4Network, Route]:
        d, rib, dist = self.dev(node), {}, DISTANCE[self.dev(node).vendor]
        for i in d.ifaces.values():
            if i.ip and self.iface_up(node, i.name):
                self._install(rib, Route(i.ip.network, "direct", 0, 0, [(i.name, None)], i.line))
        for prefix, metric, hops, note, line in self._ospf_routes(node):
            kind = "ospf-ext" if note.startswith("external") else "ospf"
            self._install(rib, Route(prefix, kind, dist[kind], metric, hops, line, note))
        for s in d.statics:
            r = Route(s.prefix, "static", s.preference or dist["static"], 0, [], s.line)
            if s.iface == "aggregate":
                if not any(p != s.prefix and p.subnet_of(s.prefix) for p in rib):
                    continue
                r.proto = "aggregate"
            if s.nexthop is None:
                r.discard = True
            else:
                hops = self._resolve(d, rib, s.nexthop, s.iface)
                if not hops:
                    continue
                r.hops = hops
            old = rib.get(r.prefix)
            if old and old.proto == "static" and old.distance == r.distance and not r.discard:
                old.hops = old.hops + [h for h in r.hops if h not in old.hops]
            else:
                self._install(rib, r)
        options = [b for b in self.bgp_in.get(node, []) if self._resolve(d, rib, b.nexthop, None, recursive=True)]
        for prefix in {b.prefix for b in options}:
            b = min(
                (b for b in options if b.prefix == prefix),
                key=lambda b: (-b.local_pref, b.as_path, not b.external, b.source),
            )
            kind = "bgp" if b.external else "ibgp"
            hops = self._resolve(d, rib, b.nexthop, None, recursive=True)
            note = f"BGP from {b.source}, local preference {b.local_pref}"
            self._install(rib, Route(prefix, kind, dist[kind], 0, hops, b.line, note))
        return rib

    @staticmethod
    def _resolve(d: Device, rib, nh: IPv4Address, iface: str | None, recursive: bool = False):
        for r in rib.values():
            if r.proto == "direct" and nh in r.prefix:
                name = r.hops[0][0]
                if d.vendor == "asa" and iface and d.ifaces[name].nameif != iface:
                    return []
                return [(name, nh)]
        if d.vendor == "huawei" or recursive:
            via = [r for r in rib.values() if nh in r.prefix and r.prefix != DEFAULT and not r.discard]
            if via:
                return [(i, h or nh) for i, h in max(via, key=lambda r: r.prefix.prefixlen).hops]
        return []

    def _ospf_graph(self, nodes: list[str]) -> None:
        self.adjacency: dict[str, list[tuple[str, int, str, IPv4Address]]] = defaultdict(list)
        self.ospf_faults: list[str] = []
        speakers = []
        for n in nodes:
            d = self.dev(n)
            for i in d.ifaces.values():
                if d.ospf and i.ospf_area and i.ip and (n, i.name) in self.l3 and not i.ospf_passive:
                    speakers.append((n, i, self.l3[(n, i.name)]))
        together = defaultdict(list)
        for sp in speakers:
            together[sp[2]].append(sp)
        for a, ia, sa in speakers:
            in_time(self.until)
            for b, ib, _ in together[sa]:
                if a == b or ia.ip.network != ib.ip.network:
                    continue
                if ia.ospf_area != ib.ospf_area:
                    self.ospf_faults.append(f"{a} and {b} disagree on the OSPF area")
                    continue
                if ia.ip_mtu != ib.ip_mtu and (ia.ospf_mtu_check or ib.ospf_mtu_check):
                    self.ospf_faults.append(f"{a} {ia.name} and {b} {ib.name} have different MTUs, OSPF stays down")
                    continue
                self.adjacency[a].append((b, self._ospf_cost(a, ia), ia.name, ib.ip.ip))
        self.spf = {n: self._dijkstra(n) for n in nodes if self.dev(n).ospf}

    def _ospf_cost(self, node: str, i: Iface) -> int:
        d = self.dev(node)
        if d.ospf_overload:
            return OVERLOAD
        if i.ospf_cost:
            return i.ospf_cost
        return max(1, d.ospf_reference // speed_mbps(i.name))

    def _dijkstra(self, src: str) -> dict[str, tuple[int, list[tuple[str, IPv4Address]]]]:
        out: dict[str, tuple[int, list]] = {src: (0, [])}
        heap = [(0, src)]
        done = set()
        while heap:
            cost, n = heapq.heappop(heap)
            if n in done:
                continue
            done.add(n)
            for far, c, name, ip in self.adjacency[n]:
                hops = [(name, ip)] if n == src else out[n][1]
                total = cost + c
                if far not in out or total < out[far][0]:
                    out[far] = (total, list(hops))
                    heapq.heappush(heap, (total, far))
                elif total == out[far][0] and far != src:
                    out[far][1].extend(h for h in hops if h not in out[far][1])
        return out

    def _ospf_routes(self, node: str):
        if node not in self.spf:
            return
        internal, external = {}, {}
        for far, (cost, hops) in self.spf[node].items():
            if far == node:
                continue
            d = self.dev(far)
            for i in d.ifaces.values():
                if i.ospf_area and i.ip and self.iface_up(far, i.name):
                    loop = i.name.lower().startswith("lo")
                    p = IPv4Network(f"{i.ip.ip}/32") if loop else i.ip.network
                    self._ospf_best(internal, p, cost + (0 if loop else self._ospf_cost(far, i)), hops, f"from {far}", i.line)
            for p, line in self._ospf_externals(far):
                # Type 2: the outside metric is the same everywhere, so the distance to the originator decides.
                self._ospf_best(external, p, cost, hops, f"external from {far}", line)
        for table in (internal, external):
            for p, (cost, hops, note, line) in table.items():
                yield p, cost, hops, note, line

    @staticmethod
    def _ospf_best(table, prefix, cost, hops, note, line) -> None:
        old = table.get(prefix)
        if old is None or cost < old[0]:
            table[prefix] = (cost, list(hops), note, line)
        elif cost == old[0] and len(old[1]) < MAX_PATHS:
            old[1].extend(h for h in hops if h not in old[1])

    def _ospf_externals(self, node: str) -> list[tuple[IPv4Network, int]]:
        d, out = self.dev(node), []
        rib = self.rib.get(node, {})
        if d.ospf_default:
            r = rib.get(DEFAULT)
            if d.ospf_default_always or (r and r.proto not in ("ospf", "ospf-ext")):
                out.append((DEFAULT, d.ospf_default_line))
        if d.ospf_import_static:
            out += [(p, r.line) for p, r in rib.items() if r.proto == "static" and p != DEFAULT]
        for name in d.ospf_exports:
            for p, r in rib.items():
                if r.proto in ("ospf", "ospf-ext"):
                    continue
                accept, term = self.evaluate(d, [name], p, r.proto, default=False)
                if accept:
                    out.append((p, term.line if term else r.line))
        return out

    # ---- BGP

    def evaluate(self, d: Device, names: list[str], prefix: IPv4Network, proto: str, default: bool):
        """Run a Junos policy chain. Returns (accepted, term that decided) and leaves changes in the term."""
        for name in names:
            for t in d.policies.get(name, []):
                if not self._term_matches(d, t, prefix, proto):
                    continue
                if t.accept is not None:
                    return t.accept, t
        return default, None

    @staticmethod
    def _term_matches(d: Device, t: Term, prefix: IPv4Network, proto: str) -> bool:
        if t.protocols and {"ibgp": "bgp", "ospf-ext": "ospf"}.get(proto, proto) not in t.protocols:
            return False
        if not t.prefixes and not t.prefix_lists:
            return True
        for p, how, _ in t.prefixes:
            if prefix == p and how != "longer" or how != "exact" and prefix != p and prefix.subnet_of(p):
                return True
        return any(prefix == p for name in t.prefix_lists for p, _ in d.prefix_lists.get(name, []))

    def _changes(self, d: Device, names: list[str], prefix: IPv4Network, proto: str) -> list[Term]:
        out = []
        for name in names:
            for t in d.policies.get(name, []):
                if self._term_matches(d, t, prefix, proto):
                    out.append(t)
                    if t.accept is not None:
                        return out
        return out

    def _bgp(self, nodes: list[str]) -> None:
        self.sessions = []
        self.bgp_in = {n: [] for n in nodes}
        for n in nodes:
            d = self.dev(n)
            for g in d.bgp.values():
                for ip, line in g.neighbors.items():
                    if g.external:
                        self._ebgp(n, d, g, ip, line)
        external = {n: list(v) for n, v in self.bgp_in.items()}
        for n in nodes:
            d = self.dev(n)
            for g in d.bgp.values():
                for ip in g.neighbors:
                    peer = None if g.external else self._ibgp_peer(n, g, ip)
                    if peer is None:
                        continue
                    self.sessions.append((n, peer, g.name))
                    for b in external[n]:
                        terms = self._changes(d, g.exports, b.prefix, "bgp")
                        if any(t.accept is False for t in terms):
                            continue
                        nh = g.local_address if any(t.next_hop_self for t in terms) else b.nexthop
                        installed = self.rib[n].get(b.prefix)
                        if nh and installed and installed.proto == "bgp":
                            self.bgp_in[peer].append(BgpRoute(b.prefix, nh, b.local_pref, b.as_path, False, n, g.line))

    def _ebgp(self, n: str, d: Device, g, ip: IPv4Address, line: int) -> None:
        p = next((p for p in self.net.providers.values() if p.ip.ip == ip and self.up(p.name)), None)
        if p is None or g.peer_as != p.asn or d.asn is None:
            return
        sid = self.l3.get((p.name, "nic"))
        mine = next((i for i in d.ifaces.values() if i.ip and ip in i.ip.network and self.l3.get((n, i.name)) == sid), None)
        if sid is None or mine is None:
            return
        self.sessions.append((n, p.name, g.name))
        for prefix in p.announces:
            terms = self._changes(d, g.imports, prefix, "bgp")
            if any(t.accept is False for t in terms):
                continue
            pref = next((t.local_pref for t in terms if t.local_pref is not None), 100)
            self.bgp_in[n].append(BgpRoute(prefix, ip, pref, 1, True, p.name, line))

    def _ibgp_peer(self, n: str, g, ip: IPv4Address) -> str | None:
        for m, rib in self.rib.items():
            if m == n:
                continue
            d = self.dev(m)
            if not any(i.ip and i.ip.ip == ip and self.iface_up(m, i.name) for i in d.ifaces.values()):
                continue
            back = [h for h in d.bgp.values() if not h.external and g.local_address in h.neighbors]
            if not back or not self._reaches(self.rib[n], ip) or not self._reaches(rib, g.local_address):
                return None
            return m
        return None

    @staticmethod
    def _reaches(rib, ip: IPv4Address) -> bool:
        return any(ip in r.prefix and r.prefix != DEFAULT and not r.discard for r in rib.values())

    def _announce(self) -> None:
        """What each provider hears from us, and what we have but do not tell them."""
        self.announced: list[tuple[IPv4Network, str, str, int, int]] = []  # prefix, provider, router, path, line
        self.withheld: list[tuple[IPv4Network, str, str]] = []
        for n, p, gname in self.sessions:
            if p not in self.net.providers:
                continue
            d = self.dev(n)
            g = d.bgp[gname]
            for prefix, r in self.rib[n].items():
                if prefix == DEFAULT:
                    continue
                accept, term = self.evaluate(d, g.exports, prefix, r.proto, default=r.proto in ("bgp", "ibgp"))
                if accept and prefix.prefixlen <= 24:
                    extra = sum(t.prepend for t in self._changes(d, g.exports, prefix, r.proto))
                    line = next((ln for x in (term.prefix_lists if term else []) for q, ln in d.prefix_lists.get(x, [])
                                 if q == prefix), term.line if term else g.line)  # fmt: skip
                    self.announced.append((prefix, p, n, 1 + extra, line))
                else:
                    self.withheld.append((prefix, p, n))
