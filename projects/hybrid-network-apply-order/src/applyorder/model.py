"""The network as it is after any set of steps, and what each required flow does in it."""

from dataclasses import dataclass, field
from functools import cached_property
from ipaddress import ip_address
from math import inf
from time import monotonic

import yaml

from .facts import QUIET, READERS, Fact, net, read
from .plan import InputError, Plan, World

ROUTES = {"aws_ec2_transit_gateway_route", "aws_route", "azurerm_route"}
SPLITTABLE = {"tgw_route", "aws_route", "az_route"}
RULES = {"aws_vpc_security_group_ingress_rule", "aws_vpc_security_group_egress_rule", "aws_security_group_rule", "aws_network_acl_rule", "azurerm_network_security_rule"}
NO_WAY_BACK = {
    "aws_vpn_connection": "AWS gives a new tunnel new addresses and keys, so the far side must be changed too",
    "aws_ec2_transit_gateway": "a new transit gateway gets a new id and none of its attachments",
    "azurerm_public_ip": "Azure gives a new address, so every far side must be changed too",
    "aws_eip": "AWS gives a new address, so every far side must be changed too",
    "azurerm_virtual_network_gateway": "a new gateway takes up to 45 minutes to build",
}
PULLS = "Terraform makes that first, even with -target"
USED = "That one still uses it, and -target does not remove it for you"
REPLY_PORT = 50000
MAX_PER_FLOW = 12


@dataclass
class Change:
    id: str
    workspace: str
    address: str
    type: str
    action: str
    create_first: bool = False
    minutes: float = 1
    needs: dict = field(default_factory=dict)  # change id -> why it must come first
    no_way_back: str = ""
    unchecked: str = ""
    note: str = ""


@dataclass(frozen=True)
class Hop:
    where: str
    detail: str
    source: str = ""


@dataclass(frozen=True)
class Trace:
    up: bool
    code: str
    reason: str
    forward: tuple
    back: tuple
    signature: tuple = field(default=(), repr=False)


@dataclass(frozen=True)
class Flow:
    name: str
    src: str
    dst: str
    proto: str
    port: int
    allowed: float


@dataclass(frozen=True)
class Edit:
    id: str
    title: str
    why: str
    code: str


class Lost(Exception):
    def __init__(self, code, reason, hops):
        self.code, self.reason, self.hops = code, reason, tuple(hops)


def short(resource_id):
    return str(resource_id).split(":", 1)[-1]


class Entry:
    __slots__ = ("data", "source", "add", "rem")

    def __init__(self, fact, add=None, rem=None):
        self.data, self.source, self.add, self.rem = fact.data, fact.source, add, rem


class View:
    """The facts at one moment. It notes which steps the answer depended on."""

    def __init__(self, model, state):
        self.model = model
        self.mask, self.half = state
        self.touched = 0

    def _done(self, bit, adding):
        self.touched |= 1 << bit
        if bit == self.half:
            return self.model.changes[bit].create_first == adding
        return bool(self.mask >> bit & 1)

    def find(self, kind, test=lambda d: True):
        for e in self.model.facts.get(kind, ()):
            if test(e.data):
                added = e.add is None or self._done(e.add, True)
                removed = e.rem is not None and self._done(e.rem, False)
                if added and not removed:
                    yield e.data, e.source

    # ---- places

    def locate(self, ip):
        if any(ip in p for p in self.model.site_prefixes):
            return ("site", None, None)
        for (subnet, vpc, _), _ in self.find("aws_subnet", lambda d: ip in net(d[2])):
            return ("aws", subnet, vpc)
        for (subnet, vnet, _), _ in self.find("az_subnet", lambda d: ip in net(d[2])):
            return ("azure", subnet, vnet)
        return None

    @staticmethod
    def longest(rows, at):
        best = max((net(d[at]).prefixlen for d, _ in rows), default=None)
        return [(d, s) for d, s in rows if net(d[at]).prefixlen == best]

    # ---- one direction, as a list of the paths a packet may take

    def paths(self, src, dst):
        place = self.locate(src)
        if place is None:
            raise Lost("no_place", f"No subnet or site holds {src}", [])
        kind, where, network = place
        hops = [Hop({"aws": "AWS subnet", "azure": "Azure subnet", "site": self.model.site_name}[kind], f"{src} is in {short(where) if where else self.model.site_name}", where or "")]
        if kind == "aws":
            return self.from_aws(where, network, dst, hops)
        if kind == "azure":
            return self.from_azure(where, network, dst, hops)
        return self.from_site(dst, [])

    def deliver(self, place, hops):
        names = {"aws": "AWS subnet", "azure": "Azure subnet", "site": self.model.site_name}
        return [(*hops, Hop(names[place[0]], f"Arrives in {short(place[1]) if place[1] else self.model.site_name}", place[1] or ""))]

    def from_aws(self, subnet, vpc, dst, hops):
        target = self.locate(dst)
        if target and target[0] == "aws" and target[2] == vpc:
            return self.deliver(target, hops)
        table = next((d[1] for d, _ in self.find("aws_subnet_rt", lambda d: d[0] == subnet)), None)
        table = table or next((d[1] for d, _ in self.find("main_rt", lambda d: d[0] == vpc)), f"{vpc}#main")
        rows = self.longest(list(self.find("aws_route", lambda d: d[0] == table and dst in net(d[1]))), 1)
        if not rows:
            raise Lost("no_route", f"{short(table)} has no route for {dst}", hops)
        (_, cidr, kind, gateway), source = rows[0]
        if kind != "transit_gateway_id":
            raise Lost("unreadable", f"{short(source)} sends {cidr} to {short(gateway)}, which this tool does not follow", hops)
        hops = [*hops, Hop("AWS route table", f"{cidr} goes to {short(gateway)}", source)]
        attached = next((d[0] for d, _ in self.find("attach_vpc", lambda d: d[1] == gateway and d[2] == vpc)), None)
        if attached is None:
            raise Lost("no_route", f"The VPC has no attachment to {short(gateway)}", hops)
        return self.through_tgw(gateway, attached, dst, hops)

    def tgw_table(self, tgw, attachment):
        table = next((d[1] for d, _ in self.find("tgw_assoc", lambda d: d[0] == attachment)), None)
        if table is None and any(d[1] for d, _ in self.find("tgw", lambda d: d[0] == tgw)):
            opted_out = any(not d[3] for d, _ in self.find("attach_vpc", lambda d: d[0] == attachment))
            table = None if opted_out else f"{tgw}#default"
        return table

    def through_tgw(self, tgw, arrived_on, dst, hops):
        table = self.tgw_table(tgw, arrived_on)
        if table is None:
            raise Lost("no_route", f"Traffic arriving on {short(arrived_on)} is dropped: it is associated with no transit gateway route table", hops)
        rows = [(d, s) for d, s in self.find("tgw_route", lambda d: d[0] == table and dst in net(d[1]))]
        rows += self.propagated(tgw, table, dst)
        best = self.longest(rows, 1)
        if not best:
            raise Lost("no_route", f"{short(table)} has no route for {dst}", hops)
        (_, cidr, attachment), source = best[0]
        if attachment is None:
            raise Lost("no_route", f"{short(source)} is a blackhole for {cidr}", hops)
        hops = [*hops, Hop("AWS transit gateway", f"{cidr} goes to {short(attachment)}", source)]
        vpc = next((d[2] for d, _ in self.find("attach_vpc", lambda d: d[0] == attachment)), None)
        if vpc:
            target = self.locate(dst)
            if target and target[0] == "aws" and target[2] == vpc:
                return self.deliver(target, hops)
            raise Lost("no_route", f"No subnet in {short(vpc)} holds {dst}", hops)
        return self.through_tunnel(attachment, dst, hops)

    def propagated(self, tgw, table, dst):
        for (attachment, _), source in self.find("tgw_prop", lambda d: d[1] == table):
            yield from self.vpc_ranges(attachment, table, dst, source)
        if table == f"{tgw}#default" and any(d[2] for d, _ in self.find("tgw", lambda d: d[0] == tgw)):
            for (attachment, *_), source in self.find("attach_vpc", lambda d: d[1] == tgw and d[4]):
                yield from self.vpc_ranges(attachment, table, dst, source)

    def vpc_ranges(self, attachment, table, dst, source):
        for (_, _, vpc, *_), _ in self.find("attach_vpc", lambda d: d[0] == attachment):
            ranges = [c for d, _ in self.find("vpc", lambda d, v=vpc: d[0] == v) for c in d[1]] or [d[2] for d, _ in self.find("aws_subnet", lambda d, v=vpc: d[1] == v)]
            for cidr in ranges:
                if dst in net(cidr):
                    yield (table, cidr, attachment), source

    def through_tunnel(self, end, dst, hops):
        name, far = self.model.far_end(end)
        if name is None:
            raise Lost("unreadable", f"The site file does not say what is on the far end of {short(end)}", hops)
        for side in (end, far):
            if side.startswith(("site", "elsewhere")):
                continue
            if not any(self.find("conn", lambda d, s=side: d[0] == s)) and not any(self.find("vpn", lambda d, s=side: d[0] == s)):
                raise Lost("no_tunnel", f"Tunnel {name} is not up: {short(side)} does not exist at this point", hops)
        hops = [*hops, Hop("Tunnel", f"Tunnel {name}", name)]
        if len(hops) > 14:
            raise Lost("loop", f"The route to {dst} goes round in a loop", hops)
        if far == "site":
            return self.from_site(dst, hops)
        if far == "elsewhere":
            raise Lost("unreadable", f"Tunnel {name} leaves the network described here", hops)
        vpn = next((d for d, _ in self.find("vpn", lambda d: d[0] == far)), None)
        if vpn:
            return self.through_tgw(vpn[1], far, dst, hops)
        gateway = next(d[1] for d, _ in self.find("conn", lambda d: d[0] == far))
        vnet = self.vnet_of(gateway)
        target = self.locate(dst)
        if target and target[0] == "azure" and target[2] == vnet:
            return self.deliver(target, [*hops, Hop("Azure VPN gateway", f"{short(gateway)} hands it to the network", gateway)])
        raise Lost("no_route", f"{short(gateway)} does not pass traffic from one tunnel to another without BGP, and {dst} is not in its network", hops)

    def from_site(self, dst, hops):
        hops = [*hops, Hop(f"{self.model.site_name} firewall", "Checked by the stateful firewall", "firewall")]
        if any(dst in p for p in self.model.site_prefixes):
            return self.deliver(("site", None, None), hops)
        rows = self.longest(list(self.find("site_route", lambda d: dst in net(d[0]))), 0)
        if not rows:
            raise Lost("no_route", f"{self.model.site_name} has no route for {dst}", hops)
        return self.through_tunnel(self.model.site_end(rows[0][0][1]), dst, hops)

    def vnet_of(self, gateway):
        subnet = next((d[1] for d, _ in self.find("vgw", lambda d: d[0] == gateway)), None)
        return next((d[1] for d, _ in self.find("az_subnet", lambda d: d[0] == subnet)), None)

    def gateway_ranges(self, vnet, test):
        for (conn, gateway, lng), _ in self.find("conn"):
            if self.vnet_of(gateway) == vnet:
                for (_, cidr), source in self.find("lng", lambda d, lng=lng: d[0] == lng and test(d[1])):
                    yield (conn, cidr), source

    def from_azure(self, subnet, vnet, dst, hops):
        table = next((d[1] for d, _ in self.find("az_subnet_rt", lambda d: d[0] == subnet)), None)
        own = [(d, s) for d, s in self.find("az_route", lambda d: d[0] == table and "/" in d[1] and dst in net(d[1]))] if table else []
        learns = not table or all(d[1] for d, _ in self.find("az_rt", lambda d: d[0] == table))
        learned = [((None, cidr, "VirtualNetworkGateway"), source) for (_, cidr), source in self.gateway_ranges(vnet, lambda c: dst in net(c))] if learns else []
        local = [((None, c, "VnetLocal"), vnet) for (_, cidrs), _ in self.find("vnet", lambda d: d[0] == vnet) for c in cidrs if dst in net(c)]
        # At equal length a route of your own beats a system one, and max() keeps the first.
        rows = self.longest([*own, *local, *learned], 1)
        if not rows:
            raise Lost("no_route", f"No Azure route covers {dst}", hops)
        (_, cidr, step), source = rows[0]
        if step == "VnetLocal":
            target = self.locate(dst)
            if target and target[0] == "azure" and target[2] == vnet:
                return self.deliver(target, hops)
            raise Lost("no_route", f"No subnet in {short(vnet)} holds {dst}", hops)
        if step != "VirtualNetworkGateway":
            code = "no_route" if step in ("None", "Internet") else "unreadable"
            raise Lost(code, f"{short(source)} sends {cidr} to {step}" + ("" if code == "no_route" else ", which this tool does not follow"), hops)
        if own and rows[0][1] == own[0][1]:
            hops = [*hops, Hop("Azure route table", f"{cidr} goes to the VPN gateway", source)]
        ranges = self.longest(list(self.gateway_ranges(vnet, lambda c: dst in net(c))), 1)
        if not ranges:
            raise Lost("no_route", f"The Azure VPN gateway has no connection whose far side covers {dst}", hops)
        found, lost = [], None
        for (conn, cidr), source in ranges:
            also = "; another connection claims the same range, so Azure may use either" if len(ranges) > 1 else ""
            try:
                found += self.through_tunnel(conn, dst, [*hops, Hop("Azure VPN gateway", f"{cidr} goes to {short(conn)}{also}", source)])
            except Lost as err:
                lost = err
        if lost:
            raise lost
        return found

    # ---- filters

    def sg_ok(self, way, ip, other, proto, port):
        eni = next((d for d, _ in self.find("eni", lambda d: net(d[0]).network_address == ip)), None)
        if eni is None or not eni[1]:
            return
        groups = eni[1]
        if any(g not in self.model.world.resources for g in groups):
            return  # rules nobody showed us; blind_spots() says so
        others = next((d[1] for d, _ in self.find("eni", lambda d: net(d[0]).network_address == other)), ())

        def matches(d):
            if d[0] not in groups or d[1] != way or d[2] not in ("any", proto) or not d[3][0] <= port <= d[3][1]:
                return False
            return d[4] in others if ":" in d[4] or "/" not in d[4] else other in net(d[4])

        if not any(self.find("sg_rule", matches)):
            word = "from" if way == "in" else "to"
            raise Lost("denied", f"{', '.join(map(short, groups))} has no rule that allows {proto} {port} {word} {other}", [])

    def nacl_ok(self, subnet, egress, other, proto, ports):
        acl = next((d[0] for d, _ in self.find("nacl_subnet", lambda d: d[1] == subnet)), None)
        if acl is None:
            return
        rules = sorted(self.find("nacl_rule", lambda d: d[0] == acl and d[1] == egress and d[3] in ("any", proto) and other in net(d[5])), key=lambda f: f[0][2])
        low, high = ports
        for d, source in rules:
            a, b = d[4]
            if d[3] == "any" or (a <= low and high <= b):
                if d[6]:
                    return
                raise Lost("denied", f"{short(source)} denies {proto} {low}{'' if low == high else f'-{high}'}", [])
            if not d[6] and a <= high and low <= b:
                raise Lost("denied", f"{short(source)} denies part of {proto} {low}-{high}", [])
        what = f"{proto} {ports[0]}" if ports[0] == ports[1] else f"replies on {proto} {ports[0]}-{ports[1]}"
        raise Lost("denied", f"{short(acl)} has no {'outbound' if egress else 'inbound'} rule for {what}: a network ACL does not remember connections", [])

    def nsg_ok(self, subnet, vnet, inbound, src, dst, proto, port):
        here = dst if inbound else src
        nic = next((d[0] for d, _ in self.find("nic", lambda d: net(d[1]).network_address == here)), None)
        for (nsg, _), _ in list(self.find("nsg_on", lambda d: d[1] in (subnet, nic))):

            def covers(prefixes, ip):
                for p in prefixes:
                    if p == "*" or ("/" in p or p[0].isdigit()) and ip in net(p):
                        return True
                    if p == "VirtualNetwork" and self.in_vnet_tag(vnet, ip):
                        return True
                return False

            def matches(d, nsg=nsg, covers=covers):
                if d[0] != nsg or d[1] != inbound or d[4] not in ("any", proto) or not any(a <= port <= b for a, b in d[8]):
                    return False
                return covers(d[6], src) and covers(d[7], dst)

            rules = sorted(self.find("nsg_rule", matches), key=lambda f: f[0][2])
            if rules:
                if not rules[0][0][3]:
                    raise Lost("denied", f"Rule {rules[0][0][5]} in {short(nsg)} denies {proto} {port}", [])
            elif not (self.in_vnet_tag(vnet, src) and self.in_vnet_tag(vnet, dst)):
                raise Lost("denied", f"{short(nsg)} falls through to Azure's default deny for {proto} {port}", [])

    def in_vnet_tag(self, vnet, ip):
        if any(ip in net(c) for d, _ in self.find("vnet", lambda d: d[0] == vnet) for c in d[1]):
            return True
        return any(True for _ in self.gateway_ranges(vnet, lambda c: ip in net(c)))

    def firewall_allows(self, src, dst, proto, port):
        for d, _ in sorted(self.find("fw", lambda d: src in net(d[2]) and dst in net(d[3]) and d[4] in ("any", proto) and d[5][0] <= port <= d[5][1]), key=lambda f: f[0][0]):
            return d[1], d[6]
        return None, False

    def firewall_ok(self, flow, src, dst, forward, back):
        out, home = (any(h.source == "firewall" for h in p) for p in (forward, back))
        if not (out or home):
            return
        name = self.model.site_name
        if out:
            rule, ok = self.firewall_allows(src, dst, flow.proto, flow.port)
            if not ok:
                raise Lost("denied", f"The {name} firewall " + (f"rule {rule} denies it" if rule else "has no rule that allows it"), forward)
        if out and home:
            return
        # Bypass skips the check for an open connection, never the rules.
        bypass = any(self.find("bypass", lambda d: any(src in net(a) and dst in net(b) for a, b in (d, d[::-1]))))
        if flow.proto == "udp" or bypass:
            if home and not self.firewall_allows(dst, src, flow.proto, REPLY_PORT)[1]:
                raise Lost("denied", f"The reply crosses the {name} firewall alone and no rule allows it", back)
            return
        if home:
            text = f"The request takes the direct tunnel, but the reply comes back through the {name} firewall, which never saw the connection open and drops it"
        else:
            text = f"The request goes through the {name} firewall, but the reply takes the direct tunnel, so the firewall sees half a connection and drops the rest"
        raise Lost("one_way", text, [])

    def trace(self, flow):
        src, dst = ip_address(flow.src), ip_address(flow.dst)
        forward = back = ()
        try:
            try:
                outs = self.paths(src, dst)
            except Lost as err:
                forward = err.hops
                raise
            forward = outs[0]
            a, b = self.locate(src), self.locate(dst)
            replies = (32768, 65535)
            same = a == b
            if a[0] == "aws":
                self.sg_ok("out", src, dst, flow.proto, flow.port)
                if not same:
                    self.nacl_ok(a[1], True, dst, flow.proto, (flow.port, flow.port))
            if a[0] == "azure":
                self.nsg_ok(a[1], a[2], False, src, dst, flow.proto, flow.port)
            if b[0] == "aws":
                if not same:
                    self.nacl_ok(b[1], False, src, flow.proto, (flow.port, flow.port))
                self.sg_ok("in", dst, src, flow.proto, flow.port)
            if b[0] == "azure":
                self.nsg_ok(b[1], b[2], True, src, dst, flow.proto, flow.port)
            try:
                homes = self.paths(dst, src)
            except Lost as err:
                back = err.hops
                raise Lost(err.code, "The reply is lost. " + err.reason, err.hops) from None
            back = homes[0]
            if b[0] == "aws" and not same:
                self.nacl_ok(b[1], True, src, flow.proto, replies)
            if a[0] == "aws" and not same:
                self.nacl_ok(a[1], False, dst, flow.proto, replies)
            for out in outs:
                for home in homes:
                    forward, back = out, home
                    self.firewall_ok(flow, src, dst, out, home)
            sig = (len(outs), tuple(tuple(h.source for h in p if h.where in ("Tunnel", f"{self.model.site_name} firewall")) for p in (*outs, *homes)))
            return Trace(True, "ok", "Works", outs[0], homes[0], sig)
        except Lost as err:
            return Trace(False, err.code, err.reason, tuple(forward), tuple(back), (err.code,))


class Model:
    def __init__(self, plans, site_text, edits):
        self.deadline = inf
        if not plans:
            raise InputError("No plan given. Paste at least one terraform show -json output.")
        for name in plans:
            if not name.replace("-", "").replace("_", "").isalnum() or name.startswith(("site", "elsewhere", "bypass")):
                raise InputError(f"{name!r} cannot be a workspace name. Use letters, digits and hyphens, and not 'site'.")
        self.plans = {name: Plan(name, doc) for name, doc in plans.items()}
        self.world = World(self.plans)
        self._site(site_text)
        self.facts = {}
        self.changes = []
        self.bit = {}
        self.applied = []
        self.split = {e[6:] for e in edits if e.startswith("split:")}
        self.first = {e[6:] for e in edits if e.startswith("first:")}
        self._terraform()
        self._by_hand()
        offered = {e.id for e in self._route_edits()}
        for e in edits:
            if e.startswith("bypass:"):
                self._bypass(e)
            elif e not in offered:
                raise InputError(f"This edit does not fit the plans: {e}")
        self.edits_on = list(edits)
        self._tunnel_needs()
        self.bit = {c.id: n for n, c in enumerate(self.changes)}
        self._resolve_bits()
        self.start = (0, -1)
        self.end = ((1 << len(self.changes)) - 1, -1)
        self._cache = {f.name: [] for f in self.flows}

    # ---- the site file

    def _site(self, text):
        if not isinstance(text, str) or len(text) > 200_000:
            raise InputError("The site file must be text of at most 200 kB.")
        try:
            if any(isinstance(e, yaml.AliasEvent) for e in yaml.parse(text, yaml.SafeLoader)):
                raise InputError("The site file may not use YAML aliases (*name).")
            doc = yaml.safe_load(text)
        except yaml.YAMLError as err:
            line = getattr(getattr(err, "problem_mark", None), "line", None)
            raise InputError(f"The site file is not valid YAML{f', line {line + 1}' if line is not None else ''}.") from err
        except (ValueError, RecursionError) as err:
            raise InputError("The site file could not be read.") from err
        if not isinstance(doc, dict):
            raise InputError("The site file must have the parts site, tunnels and flows.")
        try:
            self._read_site(doc)
        except InputError:
            raise
        except (KeyError, TypeError, ValueError, AttributeError) as err:
            what = f"{err} is missing" if isinstance(err, KeyError) else str(err)
            raise InputError(f"The site file could not be read: {what}.") from err

    def _read_site(self, doc):
        self.title = str(doc.get("change") or "This change")[:200]
        site = doc.get("site") or {}
        self.site_name = str(site.get("name") or "Site")[:60]
        self.site_prefixes = [net(p) for p in site.get("prefixes") or []]
        self.site_doc = site
        self.tunnels = {}
        for name, ends in (doc.get("tunnels") or {}).items():
            if not isinstance(ends, list) or len(ends) != 2:
                raise InputError(f"Tunnel {name} needs exactly two ends.")
            self.tunnels[str(name)] = [self._end(name, e) for e in ends]
        for route in site.get("routes") or []:
            if route["tunnel"] not in self.tunnels:
                raise InputError(f"The site route to {route['to']} uses tunnel {route['tunnel']}, which is not in the list of tunnels.")
        self.flows = []
        for row in doc.get("flows") or []:
            for side in ("from", "to"):
                try:
                    ip_address(str(row[side]))
                except ValueError:
                    raise InputError(f"Flow {row.get('name')}: {row[side]!r} is not a single IP address.") from None
            proto = str(row.get("proto", "tcp")).lower()
            if proto not in ("tcp", "udp"):
                raise InputError(f"Flow {row.get('name')}: proto must be tcp or udp.")
            port, allowed = int(row["port"]), float(row.get("allowed", 0))
            if not 0 < port < 65536 or not 0 <= allowed < 1e6:
                raise InputError(f"Flow {row.get('name')}: port or allowed is out of range.")
            self.flows.append(Flow(str(row["name"])[:80], str(row["from"]), str(row["to"]), proto, port, allowed))
        if not self.flows:
            raise InputError("The site file lists no flows. Name the traffic that must survive the change.")
        if len({f.name for f in self.flows}) < len(self.flows):
            raise InputError("Two flows have the same name.")
        if len(self.flows) > 40:
            raise InputError("At most 40 flows.")
        timing = {str(k): float(v) for k, v in (doc.get("timing") or {}).items()}
        if any(not 0 <= v <= 1440 for v in timing.values()):
            raise InputError("Every timing must be between 0 and 1440 minutes.")
        self.gap = timing.get("between_steps", 2)
        self.timing = timing

    def _end(self, tunnel, text):
        if text in ("site", "elsewhere"):
            return text
        text = str(text)
        for r in self.world.resources.values():
            if text in (r.address, r.id):
                return r.id
        raise InputError(f"Tunnel {tunnel} names {text}, which is in none of the plans.")

    def far_end(self, end):
        for name, (a, b) in self.tunnels.items():
            if end == a:
                return name, b
            if end == b:
                return name, a
            if end == f"site>{name}":
                return name, b if a == "site" else a
        return None, None

    def site_end(self, tunnel):
        return f"site>{tunnel}"

    # ---- changes and the facts they add and remove

    def _put(self, fact, add=None, rem=None):
        self.facts.setdefault(fact.kind, []).append(Entry(fact, add, rem))

    def _minutes(self, kind):
        return self.timing.get(kind, self.timing.get("default", 1))

    def _terraform(self):
        for r in self.world.resources.values():
            before, after = read(self.world, r, "before"), read(self.world, r, "after")
            if not r.changed:
                for f in after or before:
                    self._put(f)
                continue
            if r.id in self.split:
                self._split(r, before, after)
                continue
            create_first = r.create_first or r.id in self.first
            change = Change(r.id, r.workspace, r.address, r.type, r.action, create_first, self._minutes(r.type), {f"{r.workspace}:{a}": USED if r.action == "delete" else PULLS for a in r.needs})
            if r.action in ("delete", "replace"):
                change.no_way_back = NO_WAY_BACK.get(r.type, "")
            if r.type not in READERS and r.type not in QUIET:
                change.unchecked = "This tool does not know what this kind of resource does to traffic"
            self.changes.append(change)
            shared = set(before) & set(after) if r.action == "update" else set()
            for f in shared:
                self._put(f)
            for f in before:
                if f not in shared:
                    self._put(f, rem=r.id)
            for f in after:
                if f not in shared:
                    self._put(f, add=r.id)
        for c in self.changes:
            for old in [n for n in c.needs if n in self.split]:
                c.needs |= {old + half: c.needs[old] for half in ("_low", "_high")}
                if c.action != "delete":
                    del c.needs[old]
            if c.id in self.world.unread and not c.unchecked:
                c.unchecked = self.world.unread[c.id][0].upper() + self.world.unread[c.id][1:]

    def _split(self, r, before, after):
        needs = {f"{r.workspace}:{a}": PULLS for a in r.needs}
        fact = after[0]
        for half, part in zip(("_low", "_high"), net(fact.data[1]).subnets(1), strict=True):
            self.changes.append(Change(r.id + half, r.workspace, r.address + half, r.type, "create", minutes=self._minutes(r.type), needs=dict(needs), note=f"Carries {part}, half of {fact.data[1]}"))
            data = (fact.data[0], str(part), *fact.data[2:])
            self._put(Fact(fact.kind, data, r.id + half), add=r.id + half)
        both = {r.id + h: "Together the halves must carry the whole range before it goes" for h in ("_low", "_high")}
        self.changes.append(Change(r.id, r.workspace, r.address, r.type, "delete", minutes=self._minutes(r.type), needs=both, note="Both halves are more specific, so the old route is idle by now"))
        for f in before:
            self._put(f, rem=r.id)

    def _by_hand(self):
        site = self.site_doc

        def rule(n, row):
            ports = str(row.get("ports", "any"))
            low, _, high = ports.partition("-")
            span = (0, 65535) if ports == "any" else (int(low), int(high or low))
            net(row["from"]), net(row["to"])
            data = (n, str(row["name"]), str(row["from"]), str(row["to"]), str(row.get("proto", "any")).lower(), span, row.get("action", "allow") == "allow")
            return Fact("fw", data, f"site:firewall:{row['name']}")

        def route(row):
            net(row["to"])
            return Fact("site_route", (str(row["to"]), row["tunnel"]), "site:routes")

        try:
            rules = {str(row["name"]): rule(n, row) for n, row in enumerate(site.get("firewall") or [])}
            routes = {str(row["to"]): route(row) for row in site.get("routes") or []}
            gone_rules, gone_routes = {}, {}
            for n, ch in enumerate(site.get("changes") or [], 1):
                cid = f"site:{n}"
                needs, minutes = {}, float(ch.get("minutes", 5))
                if not 0 <= minutes <= 1440:
                    raise InputError(f"Site change {n}: minutes must be between 0 and 1440.")
                for text in ch.get("after") or []:
                    needs[self._end(ch["name"], text)] = "The site file asks for it"
                self.changes.append(Change(cid, "site", str(ch["name"])[:120], "by_hand", "by hand", minutes=minutes, needs=needs))
                for name in ch.get("remove_rules") or []:
                    if name not in rules:
                        raise InputError(f"Site change {n} removes rule {name}, which is not in the firewall.")
                    gone_rules[name] = cid
                for to in ch.get("remove_routes") or []:
                    if str(to) not in routes:
                        raise InputError(f"Site change {n} removes the route to {to}, which is not there.")
                    gone_routes[str(to)] = cid
                for k, row in enumerate(ch.get("add_rules") or []):
                    self._put(rule(1000 * n + k, row), add=cid)
                for row in ch.get("add_routes") or []:
                    if row["tunnel"] not in self.tunnels:
                        raise InputError(f"Site change {n} uses tunnel {row['tunnel']}, which is not in the list of tunnels.")
                    self._put(route(row), add=cid)
            for name, f in rules.items():
                self._put(f, rem=gone_rules.get(name))
            for to, f in routes.items():
                self._put(f, rem=gone_routes.get(to))
        except InputError:
            raise
        except (KeyError, TypeError, ValueError, AttributeError) as err:
            raise InputError(f"The site part of the site file could not be read: {type(err).__name__} {err}.") from err

    def _bypass(self, edit):
        parts = edit[7:].split("|")
        if len(parts) != 2:
            raise InputError(f"This edit does not fit the plans: {edit}")
        a, b = (str(net(p)) for p in parts)
        on, off = f"{edit}:on", f"{edit}:off"
        minutes = self.timing.get("firewall_bypass", 5)
        note = "The rules still apply. Only the check for an open connection is skipped, for this pair"
        self.changes.append(Change(on, "site", f"Turn on state bypass between {a} and {b}", "bypass", "by hand", minutes=minutes, note=note))
        self.changes.append(Change(off, "site", f"Turn off state bypass between {a} and {b}", "bypass", "by hand", minutes=minutes, needs={on: "It has to be on first"}))
        self._put(Fact("bypass", (a, b), on), add=on, rem=off)

    def _tunnel_needs(self):
        """A tunnel to a new AWS VPN connection needs the address AWS gives it, which no plan can know."""
        known = {c.id: c for c in self.changes}
        for a, b in self.tunnels.values():
            for vpn, conn in ((a, b), (b, a)):
                made = known.get(vpn)
                far = self.world.resources.get(conn)
                if made and made.type == "aws_vpn_connection" and made.action in ("create", "replace") and far and far.after and far.type.endswith("gateway_connection"):
                    lng = known.get(self.world.link(far, "after", "local_network_gateway_id"))
                    if lng and lng.action in ("create", "update", "replace"):
                        lng.needs[vpn] = "It needs the tunnel address that AWS gives out"
                        lng.note = f"Put the real tunnel1_address of {short(vpn)} in and plan {lng.workspace} again before this step"

    def _resolve_bits(self):
        for entries in self.facts.values():
            for e in entries:
                e.add = self.bit[e.add] if e.add is not None else None
                e.rem = self.bit[e.rem] if e.rem is not None else None
        self.before_mask = []
        for c in self.changes:
            c.needs = {n: why for n, why in c.needs.items() if n in self.bit}
        direct = [sum(1 << self.bit[n] for n in c.needs) for c in self.changes]
        for n in range(len(self.changes)):
            seen, todo = 0, direct[n]
            while todo & ~seen:
                b = (todo & ~seen).bit_length() - 1
                seen |= 1 << b
                todo |= direct[b]
            if seen >> n & 1:
                raise InputError(f"{self.changes[n].address} has to come before itself. Check the order in the site file.")
            self.before_mask.append(seen)

    @cached_property
    def twins(self):
        """Steps that no listed flow notices, but that add a route next to one that moves listed traffic: the same
        table, the same new target. Done early they would drop traffic nobody listed, so they go with the others."""
        core, moved, idle = self.core, {}, {}
        for kind in SPLITTABLE:
            for e in self.facts.get(kind, []):
                if e.add is not None:
                    (moved if core >> e.add & 1 else idle).setdefault((kind, e.data[0], *e.data[2:]), []).append(e.add)
        return {bit: moved[key] for key, bits in idle.items() if key in moved for bit in bits}

    # ---- asking

    def in_time(self):
        if monotonic() > self.deadline:
            raise InputError("This takes too long to work out exactly. Split the work into two changes, or list fewer kinds of traffic.")

    def after_steps(self, ids, half=None):
        """These steps and everything that has to come before them."""
        mask = 0
        for i in ids:
            mask |= 1 << self.bit[i] | self.before_mask[self.bit[i]]
        return (mask, self.bit[half] if half else -1)

    def exposed(self, mask):
        """A state bypass is on."""
        return any(e.add is not None and mask >> e.add & 1 and not (e.rem is not None and mask >> e.rem & 1) for e in self.facts.get("bypass", []))

    def _look(self, flow, state):
        """(steps the answer depends on, answer). An answer holds for every state that agrees on those steps."""
        mask, half = state
        if half >= 0 and self.changes[half].action != "replace":
            half = -1
        cache = self._cache[flow.name]
        for touched, value, stuck, result in cache:
            if mask & touched == value and stuck == (half if half >= 0 and touched >> half & 1 else -1):
                return touched, result
        self.in_time()
        view = View(self, (mask, half))
        result = view.trace(flow)
        stuck = half if half >= 0 and view.touched >> half & 1 else -1
        cache.append((view.touched, mask & view.touched, stuck, result))
        return view.touched, result

    def ask(self, flow, state):
        return self._look(flow, state)[1]

    def states(self, state):
        return [self.ask(f, state) for f in self.flows]

    def trace(self, name, state):
        return self.ask(next(f for f in self.flows if f.name == name), state)

    @cached_property
    def core(self):
        """The steps that can change what some flow does, as a bit mask.

        Each flow is followed through every reachable mix of the steps its own answer has depended on so
        far. When a new step turns up in an answer, the walk starts again with that step included."""
        found = 0
        for flow in self.flows:
            touched, todo, seen = 0, [0], {0}
            while todo:
                mask = todo.pop()
                ready = [b for b in range(len(self.changes)) if touched >> b & 1 and not mask >> b & 1 and self.before_mask[b] & touched & ~mask == 0]
                new = self._look(flow, (mask, -1))[0]
                for b in ready:
                    if self.changes[b].action == "replace":
                        new |= self._look(flow, (mask, b))[0]
                if new & ~touched:
                    touched |= new
                    if touched.bit_count() > MAX_PER_FLOW:
                        raise InputError(f"More than {MAX_PER_FLOW} steps can change what {flow.name} does. Split the work into two changes and run them one after the other.")
                    todo, seen = [0], {0}
                    continue
                for nxt in (mask | 1 << b for b in ready):
                    if nxt not in seen:
                        seen.add(nxt)
                        todo.append(nxt)
            found |= touched
        return found

    def blind_spots(self):
        """What the answer does not cover, in words."""
        out = [f"{c.address}: {c.unchecked}" for c in self.changes if c.unchecked]
        out += [f"{short(i)}: {why}" for i, why in self.world.unread.items() if i not in self.bit]
        enis = {e.data[0]: e.data[1] for e in self.facts.get("eni", [])}
        view = View(self, self.start)
        for ip in sorted({ip for f in self.flows for ip in (f.src, f.dst)}):
            place = view.locate(ip_address(ip))
            if place and place[0] == "aws":
                if ip not in enis:
                    out.append(f"{ip}: no instance or network interface in the plans has this address, so its security groups were not checked")
                elif missing := [g for g in enis[ip] if g not in self.world.resources]:
                    out.append(f"{ip}: security group {', '.join(missing)} is in none of the plans, so its rules were not checked")
        return out

    # ---- edits that could help

    def _route_edits(self):
        for r in self.world.resources.values():
            if r.action != "replace" or r.create_first:
                continue
            before, after = read(self.world, r, "before"), read(self.world, r, "after")
            if len(before) != 1 or len(after) != 1:
                continue
            old, new = before[0], after[0]
            if r.type in ROUTES and new.kind in SPLITTABLE and old.data[:2] == new.data[:2] and net(new.data[1]).prefixlen < 32:
                cidr = net(new.data[1])
                low, high = cidr.subnets(1)
                yield Edit(
                    f"split:{r.id}", f"Split {r.address.split('.')[-1]} into two halves next to the old route",
                    f"Terraform deletes {cidr} before it makes it again, because the table cannot hold {cidr} twice. "
                    f"{low} and {high} can sit next to it and win as soon as they exist.",
                    _split_code(r, low, high),
                )  # fmt: skip
            elif r.type in ROUTES | RULES and old.data != new.data and _slot(old) != _slot(new):
                yield Edit(
                    f"first:{r.id}", f"Create the new {r.address.split('.')[-1]} before removing the old one",
                    "Terraform deletes first unless told otherwise. The old and the new one differ, so both can exist for a moment.",
                    f'resource "{r.type}" "{_name(r)}" {{\n  # ...as it is...\n  lifecycle {{\n    create_before_destroy = true\n  }}\n}}',
                )  # fmt: skip

    def edits(self):
        _ = self.core  # the walk below reads what it saw
        found = {e.id: e for e in self._route_edits()}
        if self.site_doc.get("firewall"):
            for flow in self.flows:
                if any(t.code == "one_way" for *_, t in self._cache[flow.name]):
                    pair = sorted((self._range(flow.src), self._range(flow.dst)))
                    key = "bypass:" + "|".join(pair)
                    found[key] = Edit(
                        key, f"State bypass on the {self.site_name} firewall during the move",
                        "The two clouds cannot switch in the same instant. In between, each reply takes the other path, and the firewall drops it for lack of a session. "
                        "A bypass for this one pair of networks lets it through. The rules still apply, but the traffic is not inspected while it is on, so ask the security owner.",
                        f"{self.site_name} firewall, before the first switch:\n  skip the state check for {pair[0]} <-> {pair[1]}, keep the rules\nand take it off again after the last one.",
                    )  # fmt: skip
        for e in self.edits_on:
            if e.startswith("bypass:") and e not in found:
                a, b = e[7:].split("|")
                found[e] = Edit(
                    e, f"State bypass on the {self.site_name} firewall during the move",
                    "The rules still apply. Only the check for an open connection is skipped, for this pair.",
                    f"skip the state check for {a} <-> {b}, keep the rules",
                )  # fmt: skip
        return list(found.values())

    def _range(self, ip):
        ip = ip_address(ip)
        for entries, at in ((self.facts.get("vpc", []), 1), (self.facts.get("vnet", []), 1)):
            for e in entries:
                for cidr in e.data[at]:
                    if ip in net(cidr):
                        return str(net(cidr))
        return str(next((p for p in self.site_prefixes if ip in p), f"{ip}/32"))


def _slot(fact):
    """What two of a kind cannot share: a destination in a table, a number in a rule list. Security group rules have none."""
    return fact.data if fact.kind == "sg_rule" else fact.data[:3] if fact.kind in ("nacl_rule", "nsg_rule") else fact.data[:2]


def _name(r):
    return r.address.split("[")[0].split(".")[-1]


def _split_code(r, low, high):
    target = next((a for a in ("transit_gateway_attachment_id", "transit_gateway_id", "next_hop_type") if a in (r.written or {})), None)
    field_name = "address_prefix" if r.type == "azurerm_route" else "destination_cidr_block"
    out = [f"# remove {r.type}.{_name(r)} and add"]
    for half, part in (("low", low), ("high", high)):
        out.append(f'resource "{r.type}" "{_name(r)}_{half}" {{')
        out.append(f'  {field_name} = "{part}"')
        if target:
            refs = r.written[target].get("references") or []
            out.append(f"  {target} = {refs[0] if refs else chr(34) + str((r.after or {}).get(target)) + chr(34)}")
        out.append("  # the rest as in the old route\n}")
    return "\n".join(out)


def build(plans, site_text, edits=()):
    try:
        return Model(plans, site_text, edits)
    except InputError:
        raise
    except (AttributeError, KeyError, IndexError, TypeError, ValueError, OverflowError) as err:
        raise InputError(f"A plan or the site file has a value of the wrong kind ({type(err).__name__}: {str(err)[:120]}).") from err
