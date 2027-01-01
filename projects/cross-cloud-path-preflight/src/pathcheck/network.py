"""One estate (today, or after the plan) as networks, and the walk of one packet through it.

The rules are the documented ones: longest prefix first; in Azure a user route beats a gateway route
beats a system route of the same length, and a gateway route never beats a peering that covers it; peering is not
transitive; firewalls and security groups remember a connection, network ACLs do not.
"""

from dataclasses import dataclass, field

from .plan import Res, ip, net

REPLY_PORT = 50000  # a client port from the range both clouds use for replies
PRIVATE = [net(x) for x in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "100.64.0.0/10")]
ANY = net("0.0.0.0/0")


def many(v) -> list:
    """Terraform writes one block as a list of one; some tools as the object itself."""
    if v is None or v == "":
        return []
    return list(v) if isinstance(v, (list, tuple)) else [v]


def first(v) -> dict:
    v = many(v)
    return v[0] if v and isinstance(v[0], dict) else {}


def low(v) -> str:
    return v.lower() if isinstance(v, str) else ""


@dataclass(eq=False)
class Network:
    address: str
    name: str
    cloud: str
    cidrs: list
    res: Res


@dataclass(eq=False)
class Subnet:
    address: str
    name: str
    net: Network
    cidrs: list
    res: Res
    values: dict
    role: str = ""  # gateway, firewall, delegated


@dataclass
class Route:
    prefix: object
    kind: str
    rank: int
    hop: object = None
    by: list = field(default_factory=list)
    label: str = ""


@dataclass
class Hop:
    text: str
    cloud: str
    at: str
    ok: bool | None = True
    by: list = field(default_factory=list)

    def show(self):
        return {"text": self.text, "cloud": self.cloud, "at": self.at, "ok": self.ok, "by": self.by}


@dataclass
class Leg:
    hops: list = field(default_factory=list)
    state: str = "open"  # open, blocked, unknown
    end: Subnet | None = None
    code: str = ""
    ctx: dict = field(default_factory=dict)
    firewalls: list = field(default_factory=list)
    allowed: list = field(default_factory=list)  # (address, collection, rule) of each firewall rule used
    ignored_nsg: Subnet | None = None

    def stop(self, code, text, cloud, at, by=(), state="blocked", **ctx):
        self.hops.append(Hop(text, cloud, at, False if state == "blocked" else None, list(by)))
        self.state, self.code, self.ctx = state, code, ctx
        return self

    def halt(self, *a, **k):
        """Stops inside a step of the walk, where None means the walk is over."""
        self.stop(*a, **k)

    def stop_unsure(self, text, cloud, at):
        self.stop("bgp", text, cloud, at, state="unknown")

    def note(self, text, cloud, at, by=()):
        self.hops.append(Hop(text, cloud, at, True, [b for b in by if b]))


class Estate:
    def __init__(self, resources: dict[str, Res], other: dict[str, Res] | None = None):
        """`other` is the same estate on the other side of the plan: a rule that is a resource of its own there
        also shows up inside its parent's stored values, and must not be counted from both places."""
        self.res = resources
        self.kinds: dict[str, list[Res]] = {}
        self.ids: dict[str, Res] = {}
        for r in resources.values():
            self.kinds.setdefault(r.type, []).append(r)
            if isinstance(r.values.get("id"), str):
                self.ids[low(r.values["id"])] = r
        self.own: dict[str, list[Res]] = {}
        for r in {**(other or {}), **resources}.values():
            self.own.setdefault(r.type, []).append(r)
        self._cache: dict = {}
        # Every start and end a path may name, on either side of the plan. Anything else is a spelling mistake.
        self.names = {*resources, *(other or {})}
        for r in [*(other or {}).values(), *resources.values()]:
            if r.type == "azurerm_virtual_network":
                self.names |= {f"{r.address}/{b.get('name')}" for b in many(r.values.get("subnet")) if isinstance(b, dict)}
        # Subnets that use a route table or a network security group this plan does not hold.
        self.rt_gaps: set[str] = set()
        self.nsg_gaps: set[str] = set()
        # Routes learned over BGP are not in a plan. Where one may exist, "no route" is not an answer.
        self.bgp = any(r.values.get("bgp_enabled") or r.values.get("enable_bgp") for r in self.of("azurerm_virtual_network_gateway_connection"))
        self.bgp = self.bgp or any(r.values.get("static_routes_only") is False for r in self.of("aws_vpn_connection"))
        self._networks()
        self._azure()
        self._aws()

    def of(self, kind) -> list[Res]:
        return self.kinds.get(kind, [])

    def by_id(self, value, kind=None) -> Res | None:
        r = self.ids.get(low(value)) if value else None
        return r if r is None or kind is None or r.type == kind else None

    # ------------------------------------------------------------------ networks and subnets

    def _networks(self):
        self.nets, self.subnets = {}, {}
        self.subnet_ids: dict[str, Subnet] = {}
        for r in self.of("azurerm_virtual_network"):
            self.nets[r.address] = Network(r.address, r.values.get("name") or r.address, "azure", prefixes(r.values.get("address_space")), r)
        for r in self.of("aws_vpc"):
            name = (r.values.get("tags") or {}).get("Name") or r.address
            self.nets[r.address] = Network(r.address, name, "aws", prefixes([r.values.get("cidr_block")]), r)
        for r in self.of("azurerm_subnet"):
            n = self._vnet(r.values.get("resource_group_name"), r.values.get("virtual_network_name"))
            if n:
                self._subnet(r.address, r.values.get("name") or r.address, n, prefixes(r.values.get("address_prefixes")), r, r.values, r.values.get("id"))
        for n in [n for n in self.nets.values() if n.cloud == "azure"]:
            listed = {low(s.name) for s in self.subnets.values() if s.net is n}
            listed |= {low(r.values.get("name")) for r in self.own.get("azurerm_subnet", []) if low(r.values.get("virtual_network_name")) == low(n.name)}
            for b in many(n.res.values.get("subnet")):
                if isinstance(b, dict) and low(b.get("name")) not in listed:
                    cidrs = prefixes(b.get("address_prefixes") or [b.get("address_prefix")])
                    self._subnet(f"{n.address}/{b.get('name')}", b.get("name"), n, cidrs, n.res, b, b.get("id"))
        for r in self.of("aws_subnet"):
            vpc = self.by_id(r.values.get("vpc_id"), "aws_vpc")
            if vpc:
                name = (r.values.get("tags") or {}).get("Name") or r.address
                self._subnet(r.address, name, self.nets[vpc.address], prefixes([r.values.get("cidr_block")]), r, r.values, r.values.get("id"))

    def _vnet(self, rg, name) -> Network | None:
        hits = [n for n in self.nets.values() if n.cloud == "azure" and low(n.name) == low(name)]
        exact = [n for n in hits if low(n.res.values.get("resource_group_name")) == low(rg)]
        return (exact or hits or [None])[0]

    def _subnet(self, address, name, n, cidrs, r, values, rid):
        role = {"gatewaysubnet": "gateway", "azurefirewallsubnet": "firewall"}.get(low(name), "delegated" if values.get("delegation") else "")
        s = Subnet(address, name, n, cidrs, r, values, role if n.cloud == "azure" else "")
        self.subnets[address] = s
        if rid:
            self.subnet_ids[low(rid)] = s

    def subnet_of(self, n: Network, a) -> Subnet | None:
        return next((s for s in self.subnets.values() if s.net is n and inside(a, s.cidrs)), None)

    def azure_net_of(self, a) -> Network | None:
        return next((n for n in self.nets.values() if n.cloud == "azure" and inside(a, n.cidrs)), None)

    # ------------------------------------------------------------------ Azure tables

    def _azure(self):
        self.peerings: dict[str, list] = {}
        for r in self.of("azurerm_virtual_network_peering"):
            src = self._vnet(r.values.get("resource_group_name"), r.values.get("virtual_network_name"))
            dst = self.by_id(r.values.get("remote_virtual_network_id"), "azurerm_virtual_network")
            if src and dst:
                self.peerings.setdefault(src.address, []).append((r, self.nets[dst.address]))

        self.route_tables = {low(r.values.get("id")): r for r in self.of("azurerm_route_table")}
        self.subnet_rt: dict[str, tuple[Res, str]] = {}
        self.subnet_nsg: dict[str, tuple[Res, str]] = {}
        for s in self.subnets.values():
            if s.res.type == "azurerm_virtual_network":
                if low(s.values.get("route_table_id")) in self.route_tables:
                    self.subnet_rt[s.address] = (self.route_tables[low(s.values["route_table_id"])], s.res.address)
                elif s.values.get("route_table_id"):
                    self.rt_gaps.add(s.address)
                nsg = self.by_id(s.values.get("security_group"), "azurerm_network_security_group")
                if nsg:
                    self.subnet_nsg[s.address] = (nsg, s.res.address)
                elif s.values.get("security_group"):
                    self.nsg_gaps.add(s.address)
        for r in self.of("azurerm_subnet_route_table_association"):
            s, t = self.subnet_ids.get(low(r.values.get("subnet_id"))), self.route_tables.get(low(r.values.get("route_table_id")))
            if s and t:
                self.subnet_rt[s.address] = (t, r.address)
            elif s:
                self.rt_gaps.add(s.address)
        for r in self.of("azurerm_subnet_network_security_group_association"):
            s = self.subnet_ids.get(low(r.values.get("subnet_id")))
            g = self.by_id(r.values.get("network_security_group_id"), "azurerm_network_security_group")
            if s and g:
                self.subnet_nsg[s.address] = (g, r.address)
            elif s:
                self.nsg_gaps.add(s.address)

        self.endpoints = []  # (address text, private endpoint, subnet)
        for r in self.of("azurerm_private_endpoint"):
            a = first(r.values.get("ip_configuration")).get("private_ip_address") or first(r.values.get("private_service_connection")).get("private_ip_address")
            self.endpoints.append((a if ip(a) else None, r, self.subnet_ids.get(low(r.values.get("subnet_id")))))
        # A new endpoint gets its address on apply. Until then it is tried at the next free one.
        self.assumed: dict[str, str] = {}
        taken = {a for a, _, _ in self.endpoints}
        for i, (a, r, s) in enumerate(self.endpoints):
            if a is None and s and s.cidrs:
                a = str(s.cidrs[0].network_address + 4)
                while a in taken:
                    a = str(ip(a) + 1)
                if ip(a) in s.cidrs[0]:
                    taken.add(a)
                    self.assumed[r.address] = a
                    self.endpoints[i] = (a, r, s)

        self.firewalls = []  # (ip, firewall, subnet)
        for r in self.of("azurerm_firewall"):
            c = first(r.values.get("ip_configuration"))
            s = self.subnet_ids.get(low(c.get("subnet_id")))
            a = c.get("private_ip_address")
            if s and not ip(a) and s.cidrs:
                a = str(s.cidrs[0].network_address + 4)  # Azure hands the firewall the first free address
            if s:
                self.firewalls.append((a, r, s))

    def azure_routes_of_table(self, table: Res) -> list[tuple[dict, str]]:
        own = [r for r in self.own.get("azurerm_route", []) if low(r.values.get("route_table_name")) == low(table.values.get("name")) and same_group(r, table)]
        names = {low(r.values.get("name")) for r in own}
        out = [(b, table.address) for b in many(table.values.get("route")) if isinstance(b, dict) and low(b.get("name")) not in names]
        return out + [(r.values, r.address) for r in own if self.res.get(r.address) is r]

    def nsg_rules(self, nsg: Res, direction) -> list[tuple[dict, str]]:
        own = [r for r in self.own.get("azurerm_network_security_rule", []) if low(r.values.get("network_security_group_name")) == low(nsg.values.get("name")) and same_group(r, nsg)]
        names = {low(r.values.get("name")) for r in own}
        out = [(b, nsg.address) for b in many(nsg.values.get("security_rule")) if isinstance(b, dict) and low(b.get("name")) not in names]
        out += [(r.values, r.address) for r in own if self.res.get(r.address) is r]
        return sorted([x for x in out if low(x[0].get("direction")) == direction], key=lambda x: int(x[0].get("priority") or 0))

    def links(self, n: Network) -> list[tuple[Res, Res, str]]:
        """Peerings out of a network that are connected, which takes one from each side."""
        out = []
        for r, other in self.peerings.get(n.address, []):
            back = next((b for b, m in self.peerings.get(other.address, []) if m is n), None)
            if back:
                out.append((r, back, other))
        return out

    def gateway_for(self, n: Network):
        """The VPN gateway a network uses: its own, or the one of a peer that shares it. (gateway, subnet, via)"""
        for g in self.of("azurerm_virtual_network_gateway"):
            s = self.subnet_ids.get(low(first(g.values.get("ip_configuration")).get("subnet_id")))
            if not s:
                continue
            if s.net is n:
                return g, s, []
            for p, back, other in self.links(n):
                if other is s.net and p.values.get("use_remote_gateways") and back.values.get("allow_gateway_transit"):
                    return g, s, [p.address]
        return None

    def connections(self, gateway: Res) -> list[tuple[object, Res, Res]]:
        out = []
        for c in self.of("azurerm_virtual_network_gateway_connection"):
            if low(c.values.get("virtual_network_gateway_id")) != low(gateway.values.get("id")):
                continue
            lng = self.by_id(c.values.get("local_network_gateway_id"), "azurerm_local_network_gateway")
            if lng:
                out += [(p, lng, c) for p in prefixes(lng.values.get("address_space"))]
        return out

    def azure_routes(self, s: Subnet) -> list[Route]:
        key = ("routes", s.address)
        if key in self._cache:
            return self._cache[key]
        n = s.net
        out = [Route(c, "local", 3, n, [], "the network itself") for c in n.cidrs]
        system = list(n.cidrs)
        for p, back, other in self.links(n):
            if p.values.get("allow_virtual_network_access") is False:
                continue
            system += other.cidrs
            out += [Route(c, "peering", 3, (p, back, other), [p.address], f"the peering {p.values.get('name')}") for c in other.cidrs]
        out.append(Route(ANY, "internet", 3, None, [], "Azure's default route to the internet"))
        table, by = self.subnet_rt.get(s.address, (None, None))
        propagate = True
        if table:
            v = table.values
            propagate = v.get("bgp_route_propagation_enabled", not v.get("disable_bgp_route_propagation")) is not False
            for r, address in self.azure_routes_of_table(table):
                p = net(r.get("address_prefix"))
                if p:
                    kind = {"virtualappliance": "appliance", "virtualnetworkgateway": "gateway", "vnetlocal": "local", "internet": "internet", "none": "none"}.get(low(r.get("next_hop_type")), "other")
                    hop = r.get("next_hop_in_ip_address") if kind == "appliance" else n
                    out.append(Route(p, kind, 1, hop, [address, by], f"route {r.get('name')} in {table.values.get('name')}"))
        # A user default route replaces Azure's built-in routes that drop private addresses.
        if not any(r.rank == 1 and r.prefix == ANY for r in out):
            out += [Route(p, "none", 3, None, [], "Azure's default, which drops private addresses it has no route for") for p in PRIVATE]
        gw = self.gateway_for(n) if propagate else None
        if gw:
            for p, lng, _ in self.connections(gw[0]):
                if not any(p.subnet_of(c) for c in system):
                    out.append(Route(p, "gateway", 2, n, [lng.address, *gw[2]], f"the VPN gateway, from {lng.values.get('name')}"))
        for a, pe, ps in self.endpoints:
            if a and ps and (ps.net is n or any(o is ps.net for _, _, o in self.links(n))):
                enforced = low(ps.values.get("private_endpoint_network_policies")) in ("enabled", "routetableenabled")
                beaten = enforced and any(r.rank == 1 and ip(a) in r.prefix and any(r.prefix.subnet_of(c) for c in ps.net.cidrs) for r in out)
                if not beaten:
                    out.append(Route(net(a), "endpoint", 0, ps.net, [pe.address], f"the private endpoint {pe.values.get('name')}"))
        self._cache[key] = out
        return out

    def route_at(self, s: Subnet, dst) -> Route | None:
        hits = [r for r in self.azure_routes(s) if dst in r.prefix]
        return max(hits, key=lambda r: (r.prefix.prefixlen, -r.rank), default=None)

    def nsg_allows(self, s: Subnet, nsg: Res, direction, src, dst, port):
        """(allowed, text, by, rule). None when a rule uses a name this check cannot place."""
        for rule, address in self.nsg_rules(nsg, direction):
            if low(rule.get("protocol")) not in ("*", "tcp"):
                continue
            ports = many(rule.get("destination_port_ranges")) or many(rule.get("destination_port_range"))
            sports = many(rule.get("source_port_ranges")) or many(rule.get("source_port_range"))
            if not (port_in(port, ports) and port_in(REPLY_PORT, sports)):
                continue
            a = self._nsg_side(s, src, rule, "source")
            b = self._nsg_side(s, dst, rule, "destination")
            if a is False or b is False:
                continue
            name = f"{rule.get('name')} (priority {rule.get('priority')})"
            if a is None or b is None:
                return None, f"rule {name} names a group of addresses this check cannot place", [address], rule
            return low(rule.get("access")) == "allow", f"rule {name}", [address], rule
        vnet = all(any(x in c for c in self.virtual_network_tag(s)) for x in (src, dst))
        if vnet:
            wide = any(c.prefixlen == 0 for c in self.virtual_network_tag(s))
            extra = ", which counts every address as VirtualNetwork because the route table holds 0.0.0.0/0" if wide else ""
            return True, f"the built-in rule AllowVnet{direction.capitalize()[:-5]}Bound{extra}", [], None
        if direction == "outbound" and not any(dst in p for p in PRIVATE):
            return True, "the built-in rule AllowInternetOutBound", [], None
        return False, f"the built-in rule DenyAll{direction.capitalize()[:-5]}Bound", [], None

    def _nsg_side(self, s, a, rule, side):
        if rule.get(f"{side}_application_security_group_ids"):
            return None
        names = many(rule.get(f"{side}_address_prefixes")) or many(rule.get(f"{side}_address_prefix"))
        unsure = False
        for x in names:
            if x in ("*", "Any", "0.0.0.0/0"):
                return True
            p = net(x)
            if p:
                if a in p:
                    return True
            elif low(x) == "virtualnetwork":
                if any(a in c for c in self.virtual_network_tag(s)):
                    return True
            elif low(x) == "internet":
                if not any(a in c for c in PRIVATE):
                    return True
            elif isinstance(x, str) and x.startswith("new:"):
                unsure = True
        return None if unsure else False

    def virtual_network_tag(self, s: Subnet):
        """Microsoft's definition: the network, its peers, what the gateway reaches, and the prefixes of user routes."""
        key = ("tag", s.address)
        if key not in self._cache:
            self._cache[key] = [r.prefix for r in self.azure_routes(s) if r.kind in ("local", "peering", "gateway") or r.rank == 1]
        return self._cache[key]

    def firewall_allows(self, fw: Res, src, dst, port):
        key = ("allows", fw.address, src, dst, port)
        if key not in self._cache:
            self._cache[key] = self._firewall_allows(fw, src, dst, port)
        return self._cache[key]

    def _firewall_allows(self, fw: Res, src, dst, port):
        rules, complete = self.firewall_rules(fw)
        if self.policies(fw)[1]:
            return None, "its policy has a parent that is not in this plan, and the rules of the parent come first", None, None, None
        for action, rule, collection, address in rules:
            if not {"tcp", "any"} & {low(p) for p in many(rule.get("protocols"))}:
                continue
            if not port_in(port, many(rule.get("destination_ports"))):
                continue
            a = self._fw_side(src, many(rule.get("source_addresses")), many(rule.get("source_ip_groups")))
            b = self._fw_side(dst, many(rule.get("destination_addresses")), many(rule.get("destination_ip_groups")))
            if b is False and many(rule.get("destination_fqdns")):
                b = None
            if a is False or b is False:
                continue
            name = f"rule {rule.get('name')} in {collection}"
            if a is None or b is None:
                return None, f"{name} uses names or groups this check cannot place", address, collection, rule
            return action == "allow", name, address, collection, rule
        if not complete:
            return None, "no network rule in this plan matches, but the policy also has application rules, or is itself not in this plan", None, None, None
        return False, "no rule allows it, and the firewall drops what no rule allows", None, None, None

    def policies(self, fw: Res) -> tuple[list[str], bool, bool]:
        """(ids of its policies, parent first; a parent is missing; the policy itself is in this plan)"""
        chain, at = [], low(fw.values.get("firewall_policy_id"))
        while at and at not in chain:
            chain.insert(0, at)
            r = self.by_id(at, "azurerm_firewall_policy")
            if not r:
                return chain, len(chain) > 1, len(chain) > 1
            at = low(r.values.get("base_policy_id"))
        return chain, False, True

    def firewall_rules(self, fw: Res):
        key = ("fw", fw.address)
        if key in self._cache:
            return self._cache[key]
        out = []
        chain, _, complete = self.policies(fw)
        if chain:
            groups = [g for g in self.of("azurerm_firewall_policy_rule_collection_group") if low(g.values.get("firewall_policy_id")) in chain]
            for g in sorted(groups, key=lambda g: (chain.index(low(g.values["firewall_policy_id"])), int(g.values.get("priority") or 0))):
                complete = complete and not many(g.values.get("application_rule_collection"))
                cols = [c for c in many(g.values.get("network_rule_collection")) if isinstance(c, dict)]
                for c in sorted(cols, key=lambda c: int(c.get("priority") or 0)):
                    out += [(low(c.get("action")), r, c.get("name"), g.address) for r in many(c.get("rule"))]
        else:
            cols = [c for c in self.of("azurerm_firewall_network_rule_collection") if low(c.values.get("azure_firewall_name")) == low(fw.values.get("name"))]
            for c in sorted(cols, key=lambda c: int(c.values.get("priority") or 0)):
                out += [(low(c.values.get("action")), r, c.values.get("name"), c.address) for r in many(c.values.get("rule"))]
        self._cache[key] = (out, complete)
        return self._cache[key]

    def _fw_side(self, a, names, groups):
        unsure = False
        for g in groups:
            r = self.by_id(g, "azurerm_ip_group")
            if r:
                names = names + many(r.values.get("cidrs"))
            else:
                unsure = True
        for x in names:
            if x == "*":
                return True
            if isinstance(x, str) and "-" in x and ip(x.split("-")[0]):
                lo, hi = (ip(p) for p in x.split("-", 1))
                if hi and lo <= a <= hi:
                    return True
            p = net(x)
            if p and a in p:
                return True
            if not p and isinstance(x, str) and not x[:1].isdigit():
                unsure = True
        return None if unsure else False

    # ------------------------------------------------------------------ AWS tables

    def _aws(self):
        self.aws_rt: dict[str, tuple[Res, str]] = {}
        tables = {r.values.get("id"): r for r in [*self.of("aws_route_table"), *self.of("aws_default_route_table")]}
        for r in self.of("aws_route_table_association"):
            s, t = self.subnet_ids.get(low(r.values.get("subnet_id"))), tables.get(r.values.get("route_table_id"))
            if s and t:
                self.aws_rt[s.address] = (t, r.address)
            elif s:
                self.rt_gaps.add(s.address)
        self.main_rt: dict[str, Res] = {}
        for n in self.nets.values():
            if n.cloud == "aws":
                mains = [r.values.get("route_table_id") for r in self.of("aws_main_route_table_association") if r.values.get("vpc_id") == n.res.values.get("id")]
                mains.append(n.res.values.get("main_route_table_id") or n.res.values.get("default_route_table_id"))
                hit = next((tables[m] for m in mains if m in tables), None)
                if hit:
                    self.main_rt[n.address] = hit
        self.acls: dict[str, tuple[Res, str]] = {}
        for r in self.of("aws_network_acl"):
            for sid in many(r.values.get("subnet_ids")):
                s = self.subnet_ids.get(low(sid))
                if s:
                    self.acls[s.address] = (r, r.address)
        for r in self.of("aws_network_acl_association"):
            s, a = self.subnet_ids.get(low(r.values.get("subnet_id"))), self.by_id(r.values.get("network_acl_id"), "aws_network_acl")
            if s and a:
                self.acls[s.address] = (a, r.address)

    def aws_routes(self, s: Subnet) -> list[Route]:
        key = ("routes", s.address)
        if key in self._cache:
            return self._cache[key]
        out = [Route(c, "local", 0, s.net, [], "the network itself") for c in s.net.cidrs]
        table, by = self.aws_rt.get(s.address, (self.main_rt.get(s.net.address), None))
        if table:
            name = (table.values.get("tags") or {}).get("Name") or table.address
            own = [r for r in self.own.get("aws_route", []) if r.values.get("route_table_id") == table.values.get("id")]
            listed = {r.values.get("destination_cidr_block") for r in own}
            rows = [(b, table.address) for b in many(table.values.get("route")) if isinstance(b, dict) and b.get("cidr_block") not in listed]
            rows += [({**r.values, "cidr_block": r.values.get("destination_cidr_block")}, r.address) for r in own if self.res.get(r.address) is r]
            for b, address in rows:
                p = net(b.get("cidr_block"))
                if not p:
                    continue
                kind, hop = "other", None
                if b.get("transit_gateway_id"):
                    kind, hop = "tgw", b["transit_gateway_id"]
                elif b.get("vpc_peering_connection_id"):
                    kind, hop = "peering", b["vpc_peering_connection_id"]
                elif b.get("nat_gateway_id") or str(b.get("gateway_id")).startswith("igw"):
                    kind = "internet"
                out.append(Route(p, kind, 1, hop, [address, by], f"route {p} in {name}"))
        self._cache[key] = out
        return out

    def acl_allows(self, s: Subnet, egress, other, port):
        acl, by = self.acls.get(s.address, (None, None))
        if not acl:
            return True, "", []
        rows = []
        for b in many(acl.values.get("egress" if egress else "ingress")):
            if isinstance(b, dict):
                rows.append((int(b.get("rule_no") or 0), low(b.get("action")), b, acl.address))
        for r in self.of("aws_network_acl_rule"):
            if r.values.get("network_acl_id") == acl.values.get("id") and bool(r.values.get("egress")) == egress:
                rows.append((int(r.values.get("rule_number") or 0), low(r.values.get("rule_action")), r.values, r.address))
        for number, action, b, address in sorted(rows, key=lambda x: x[0]):
            p = net(b.get("cidr_block"))
            if str(b.get("protocol")) in ("-1", "all"):
                port_ok = True
            elif str(b.get("protocol")) in ("6", "tcp"):
                port_ok = int(b.get("from_port") or 0) <= port <= int(b.get("to_port") or 0)
            else:
                port_ok = False
            if p and other in p and port_ok:
                return action == "allow", f"network ACL rule {number} ({action}s port {port})", [address]
        return False, f"no network ACL rule allows port {port}", [acl.address]

    def sg_allows(self, groups, egress, other, other_groups, port):
        """(allowed, text, by). Security groups only allow; without a match the answer is no."""
        unsure = False
        for g in groups:
            r = self.by_id(g)
            if not r or r.type not in ("aws_security_group", "aws_default_security_group"):
                unsure = True
                continue
            name = r.values.get("name") or r.address
            for rule, address in self._sg_rules(r, egress):
                proto = str(rule.get("protocol") if rule.get("protocol") is not None else rule.get("ip_protocol"))
                if proto not in ("-1", "all") and not (proto in ("tcp", "6") and int(rule.get("from_port") or 0) <= port <= int(rule.get("to_port") or 0)):
                    continue
                cidrs = many(rule.get("cidr_blocks")) + many(rule.get("cidr_ipv4"))
                if any(net(c) and other in net(c) for c in cidrs):
                    return True, f"security group {name}", [address]
                refs = many(rule.get("security_groups")) + many(rule.get("source_security_group_id")) + many(rule.get("referenced_security_group_id"))
                if rule.get("self") is True:
                    refs.append(g)
                if set(refs) & set(other_groups):
                    return True, f"security group {name}", [address]
                if many(rule.get("prefix_list_ids")) or many(rule.get("prefix_list_id")):
                    unsure = True
        names = ", ".join((self.by_id(g).values.get("name") or "") if self.by_id(g) else str(g) for g in groups)
        if unsure:
            return None, f"security group {names} uses something this check cannot place", []
        return False, f"security group {names} has no rule for it", [self.by_id(g).address for g in groups if self.by_id(g)]

    def _sg_rules(self, sg: Res, egress):
        sid, way = sg.values.get("id"), "egress" if egress else "ingress"
        own = [r for r in self.own.get(f"aws_vpc_security_group_{way}_rule", []) if r.values.get("security_group_id") == sid]
        own += [r for r in self.own.get("aws_security_group_rule", []) if r.values.get("security_group_id") == sid and r.values.get("type") == way]

        def parts(v):
            proto = str(v.get("protocol") if v.get("protocol") is not None else v.get("ip_protocol"))
            sources = many(v.get("cidr_blocks")) + many(v.get("cidr_ipv4")) + many(v.get("security_groups"))
            sources += many(v.get("source_security_group_id")) + many(v.get("referenced_security_group_id"))
            return (proto, int(v.get("from_port") or 0), int(v.get("to_port") or 0)), sources

        listed = {(k, x) for r in own for k, xs in [parts(r.values)] for x in xs}
        out = []
        for b in many(sg.values.get(way)):
            if isinstance(b, dict):
                k, _ = parts(b)
                left = {f: [x for x in many(b.get(f)) if (k, x) not in listed] for f in ("cidr_blocks", "security_groups")}
                out.append(({**b, **left}, sg.address))
        return out + [(r.values, r.address) for r in own if self.res.get(r.address) is r]

    def tgw_routes(self, tgw: Res, table_id) -> list[Route]:
        key = ("tgw", table_id)
        if key in self._cache:
            return self._cache[key]
        out = []
        for r in self.of("aws_ec2_transit_gateway_route"):
            if r.values.get("transit_gateway_route_table_id") == table_id:
                p = net(r.values.get("destination_cidr_block"))
                if p:
                    kind = "none" if r.values.get("blackhole") else "attachment"
                    out.append(Route(p, kind, 1, r.values.get("transit_gateway_attachment_id"), [r.address], f"the static route {p}"))
        chosen = {(r.values.get("transit_gateway_attachment_id"), r.address) for r in self.of("aws_ec2_transit_gateway_route_table_propagation") if r.values.get("transit_gateway_route_table_id") == table_id}
        default = tgw.values.get("default_route_table_propagation") != "disable" and tgw.values.get("propagation_default_route_table_id") == table_id
        for a in self.of("aws_ec2_transit_gateway_vpc_attachment"):
            by = [x for i, x in chosen if i == a.values.get("id")]
            if default and a.values.get("transit_gateway_id") == tgw.values.get("id") and a.values.get("transit_gateway_default_route_table_propagation") is not False:
                by = by or [a.address]
            vpc = self.by_id(a.values.get("vpc_id"), "aws_vpc")
            if by and vpc:
                out += [Route(c, "attachment", 2, a.values.get("id"), by, f"the route {c} learned from {self.nets[vpc.address].name}") for c in self.nets[vpc.address].cidrs]
        self._cache[key] = out
        return out

    def tgw_table_for(self, tgw: Res, attachment: str) -> str | None:
        for r in self.of("aws_ec2_transit_gateway_route_table_association"):
            if r.values.get("transit_gateway_attachment_id") == attachment:
                return r.values.get("transit_gateway_route_table_id")
        a = self.by_id(attachment)
        if tgw.values.get("default_route_table_association") == "disable" or (a and a.values.get("transit_gateway_default_route_table_association") is False):
            return None
        return tgw.values.get("association_default_route_table_id")

    # ------------------------------------------------------------------ names

    def resolve(self, n: Network, name: str, depth=0) -> Leg:
        """Which private address a name gives to a machine in this network."""
        leg = Leg()
        name = name.lower().rstrip(".")
        if n.cloud == "aws":
            return self._resolve_aws(n, name, leg)
        servers = many(n.res.values.get("dns_servers"))
        for r in self.of("azurerm_virtual_network_dns_servers"):
            if low(r.values.get("virtual_network_id")) == low(n.res.values.get("id")):
                servers = many(r.values.get("dns_servers"))
        if servers and depth < 3:
            host = self.azure_net_of(ip(servers[0])) if ip(servers[0]) else None
            if not host:
                return leg.stop("dns_unknown", f"{n.name} asks the DNS server {servers[0]}, which is not in this plan", "azure", n.name, state="unknown")
            if host is not n:
                leg.note(f"{n.name} asks the DNS server {servers[0]} in {host.name}", "azure", n.name, [n.address])
                return join(leg, self.resolve(host, name, depth + 1))
        return self._resolve_azure(n, name, leg)

    def zone_links(self, n: Network):
        out = []
        for r in self.of("azurerm_private_dns_zone_virtual_network_link"):
            if low(r.values.get("virtual_network_id")) == low(n.res.values.get("id")):
                out.append((low(r.values.get("private_dns_zone_name")), r))
        return out

    def records(self, zone: str, group) -> dict[str, tuple[str, str]]:
        """{label: (address, resource)} of a private zone: its A records and what private endpoints register.
        Two zones can have the same name in different resource groups, and then hold different records."""
        out = {}
        for r in self.of("azurerm_private_dns_a_record"):
            if low(r.values.get("zone_name")) == zone and low(r.values.get("resource_group_name")) == low(group):
                a = next((x for x in many(r.values.get("records")) if ip(x)), None)
                out[low(r.values.get("name"))] = (a, r.address)
        zones = {low(z.values.get("id")) for z in self.of("azurerm_private_dns_zone") if low(z.values.get("name")) == zone and low(z.values.get("resource_group_name")) == low(group)}
        for a, pe, _ in self.endpoints:
            listed = first(pe.values.get("private_dns_zone_group"))
            target = first(pe.values.get("private_service_connection")).get("private_connection_resource_id")
            if zones & {low(z) for z in many(listed.get("private_dns_zone_ids"))} and isinstance(target, str):
                out[low(target.rsplit("/", 1)[-1])] = (None if pe.address in self.assumed else a, pe.address)
        return out

    def _resolve_azure(self, n, name, leg):
        best = None
        for zone, link in self.zone_links(n):
            asked = name
            if zone.startswith("privatelink."):
                public = zone.removeprefix("privatelink.")
                if name.endswith("." + public) and not name.endswith("." + zone):
                    asked = name.removesuffix(public) + zone
            if (asked == zone or asked.endswith("." + zone)) and (best is None or len(zone) > len(best[0])):
                best = (zone, link, asked)
        if best:
            zone, link, asked = best
            label = "@" if asked == zone else asked.removesuffix("." + zone)
            found = self.records(zone, link.values.get("resource_group_name"))
            a, by = found.get(label) or found.get("*") or (None, None)
            if by and a:
                leg.note(f"{name} is {a}, from the private zone {zone}", "azure", n.name, [link.address, by])
                leg.ctx = {"ip": a}
                return leg
            if by:
                return leg.stop("dns_unknown", f"{name} gets its address only when the plan is applied", "azure", n.name, [by], state="unknown")
            return leg.stop("dns_no_record", f"{name} has no answer: {n.name} uses the private zone {zone}, and that zone has no record {label}", "azure", n.name, [link.address], net=n, zone=zone, label=label)
        holder = self.holder(name)
        if holder:
            (zone, _), public = holder
            if public:
                return leg.stop("dns_public", f"{name} gives the public address: {n.name} is not linked to the private zone {zone}", "azure", n.name, net=n, zone=zone)
            return leg.stop("dns_no_link", f"{name} has no answer: {n.name} is not linked to the private zone {zone}", "azure", n.name, net=n, zone=zone)
        return leg.stop("dns_unknown", f"No private zone in this plan holds {name}", "azure", n.name, state="unknown")

    def holder(self, name):
        """((zone, resource group), has a public name too) of the zone that could answer this name, whoever is linked."""
        zones = {(low(z.values.get("name")), low(z.values.get("resource_group_name"))) for z in self.of("azurerm_private_dns_zone")}
        for zone, group in sorted(zones, key=lambda z: (-len(z[0]), z)):
            public = zone.removeprefix("privatelink.")
            for tail, private in ((zone, True), (public, False)):
                if name.endswith("." + tail):
                    label = name.removesuffix("." + tail)
                    if label in self.records(zone, group):
                        return (zone, group), not private
        return None

    def address_of(self, name) -> str | None:
        held = self.holder(name.lower().rstrip("."))
        if held:
            (zone, group), public = held
            tail = zone.removeprefix("privatelink.") if public else zone
            return self.records(zone, group).get(name.lower().rstrip(".").removesuffix("." + tail), (None, None))[0]
        for r in self.of("aws_route53_record"):
            if low(r.values.get("name")).rstrip(".") == name.lower().rstrip("."):
                return next((x for x in many(r.values.get("records")) if ip(x)), None)
        return None

    def _resolve_aws(self, n, name, leg):
        vpc = n.res.values.get("id")
        best = None
        for a in self.of("aws_route53_resolver_rule_association"):
            rule = self.by_id(a.values.get("resolver_rule_id"), "aws_route53_resolver_rule")
            if rule and a.values.get("vpc_id") == vpc:
                domain = low(rule.values.get("domain_name")).rstrip(".")
                if (name == domain or name.endswith("." + domain)) and (best is None or len(domain) >= len(best[0])):
                    best = (domain, rule, a)
        for z in self.of("aws_route53_zone"):
            linked = any(first([v]).get("vpc_id") == vpc for v in many(z.values.get("vpc")))
            linked = linked or any(x.values.get("zone_id") in (z.values.get("zone_id"), z.values.get("id")) and x.values.get("vpc_id") == vpc for x in self.of("aws_route53_zone_association"))
            domain = low(z.values.get("name")).rstrip(".")
            if linked and name.endswith("." + domain) and (best is None or len(domain) > len(best[0])):
                best = (domain, z, None)
        if not best:
            return leg.stop("dns_no_link", f"{name} has no private answer: no resolver rule or private zone of {n.name} covers it", "aws", n.name, net=n, zone=None)
        domain, source, a = best
        if source.type == "aws_route53_zone":
            for r in self.of("aws_route53_record"):
                if r.values.get("zone_id") in (source.values.get("zone_id"), source.values.get("id")) and low(r.values.get("name")).rstrip(".") in (name, name.removesuffix("." + domain)):
                    found = next((x for x in many(r.values.get("records")) if ip(x)), None)
                    if found:
                        leg.note(f"{name} is {found}, from the private zone {domain}", "aws", n.name, [r.address])
                        leg.ctx = {"ip": found}
                        return leg
                    return leg.stop("dns_unknown", f"{name} points at something this check does not follow", "aws", n.name, [r.address], state="unknown")
            return leg.stop("dns_no_record", f"{name} has no answer: {n.name} uses the private zone {domain}, which has no such record", "aws", n.name, [source.address])
        target = first(source.values.get("target_ip")).get("ip")
        host = self.azure_net_of(ip(target)) if ip(target) else None
        if not host:
            return leg.stop("dns_unknown", f"The resolver rule for {domain} asks {target}, which is not in this plan", "aws", n.name, [source.address], state="unknown")
        leg.note(f"The resolver rule for {domain} asks {target} in {host.name}", "aws", n.name, [source.address, a.address])
        return join(leg, self.resolve(host, name, 1))

    # ------------------------------------------------------------------ the walk

    def walk(self, start: Subnet, src, dst, port, reply=False, groups=(), dst_groups=None, guarded=()) -> Leg:
        """One direction of a TCP connection. `guarded`: firewalls that already know the connection."""
        leg, here, seen, came = Leg(), start, set(), "start"
        aim = REPLY_PORT if reply else port
        if start.net.cloud == "azure" and not reply and not self._nsg(leg, start, "outbound", src, dst, port):
            return leg
        if start.net.cloud == "aws":
            if not reply and groups and not self._sg(leg, start, groups, True, dst, (), port):
                return leg
            if not inside(dst, start.cidrs) and not self._acl(leg, start, True, dst, aim):
                return leg
        while True:
            if (here.address, came) in seen:
                return leg.stop("loop", f"The packet comes back to {here.name} and goes round until it dies", here.net.cloud, here.net.name, route=None, subnet=here)
            seen.add((here.address, came))
            if here.net.cloud == "azure":
                step = self._azure_step(leg, here, src, dst, port, reply, guarded, came)
            else:
                step = self._aws_step(leg, here, dst, came)
            if step is None:
                return leg
            what, here, came = step
            if what == "deliver":
                leg.ctx["last_route"] = came
            if what == "deliver":
                break
        target = self.subnet_of(here, dst)
        cloud = here.cloud
        if target is None:
            return leg.stop("no_host", f"Arrives in {here.name}, where no subnet holds {dst}", cloud, here.name, leg.hops[-1].by if leg.hops else (), wrong=here, route=came, subnet=leg.ctx.get("last"))
        if cloud == "azure" and not reply:
            endpoint = next((pe for a, pe, _ in self.endpoints if a and ip(a) == dst), None)
            if endpoint and low(target.values.get("private_endpoint_network_policies")) not in ("enabled", "networksecuritygroupenabled"):
                nsg = self.subnet_nsg.get(target.address, (None,))[0]
                if nsg:
                    leg.ignored_nsg = target
                    leg.note(f"Network security group {nsg.values.get('name')} is attached to {target.name} but not applied to private endpoints: network policies on this subnet {policy_text(target.values)}", "azure", here.name, [target.address])
            elif not self._nsg(leg, target, "inbound", src, dst, port):
                return leg
        if cloud == "aws":
            if target is not start and not self._acl(leg, target, False, src, aim):
                return leg
            if not reply and dst_groups and not self._sg(leg, target, dst_groups, False, src, groups, port):
                return leg
        leg.end = target
        leg.hops.append(Hop(f"Arrives at {dst} in {target.name}, {here.name}", cloud, here.name, True, []))
        return leg

    def _nsg(self, leg, s, direction, src, dst, port):
        nsg, by = self.subnet_nsg.get(s.address, (None, None))
        if s.address in self.nsg_gaps:
            leg.stop("gap", f"{s.name} uses a network security group that is not in this plan", "azure", s.net.name, state="unknown")
            return False
        if not nsg:
            return True
        ok, text, rule_by, rule = self.nsg_allows(s, nsg, direction, src, dst, port)
        name = nsg.values.get("name")
        if ok:
            leg.note(f"Network security group {name} lets it {'out' if direction == 'outbound' else 'in'}: {text}", "azure", s.net.name, rule_by)
            return True
        word = "may stop it" if ok is None else "stops it"
        leg.stop("nsg", f"Network security group {name} on {s.name} {word}: {text}", "azure", s.net.name, rule_by or [nsg.address], state="unknown" if ok is None else "blocked", nsg=nsg, rule=rule, direction=direction)
        return False

    def _sg(self, leg, s, groups, egress, other, other_groups, port):
        ok, text, by = self.sg_allows(groups, egress, other, other_groups, port)
        way = "out" if egress else "in"
        if ok:
            leg.note(f"{text[:1].upper()}{text[1:]} lets it {way}", "aws", s.net.name, by)
            return True
        leg.stop("sg", f"{text[:1].upper()}{text[1:]}, so it is not let {way}", "aws", s.net.name, by, state="unknown" if ok is None else "blocked", groups=list(groups), egress=egress)
        return False

    def _acl(self, leg, s, egress, other, port):
        ok, text, by = self.acl_allows(s, egress, other, port)
        if ok:
            return True
        leg.stop("acl", f"{s.name} drops it: {text}", "aws", s.net.name, by)
        return False

    def _azure_step(self, leg, s, src, dst, port, reply, guarded, came):
        n, r = s.net, self.route_at(s, dst)
        leg.ctx["last"] = s
        if s.address in self.rt_gaps:
            return leg.halt("gap", f"{s.name} uses a route table that is not in this plan", "azure", n.name, state="unknown")
        where = {"gateway": f"The VPN gateway in {n.name}", "firewall": f"The firewall subnet of {n.name}"}.get(s.role, f"Subnet {s.name}")
        if r is None:
            return leg.halt("no_route", f"{where} has no route to {dst}", "azure", n.name, route=None, subnet=s)
        by = [b for b in r.by if b]
        if r.kind in ("local", "peering", "endpoint"):
            target = r.hop[2] if r.kind == "peering" else r.hop
            if target is not n:
                hit = next(((p, back) for p, back, o in self.links(n) if o is target), None)
                if hit is None:
                    return leg.halt("no_route", f"{n.name} is not peered with {target.name}", "azure", n.name, by, route=r, subnet=s)
                p, back = hit
                shares = p.values.get("allow_gateway_transit") and back.values.get("use_remote_gateways")
                if s.role == "gateway" and not shares:
                    return leg.halt("no_transit", f"{target.name} does not use the VPN gateway in {n.name}, so traffic from the VPN is not passed on to it", "azure", n.name, by, route=r, subnet=s)
                if s.role != "gateway" and not inside(src, n.cidrs) and not back.values.get("allow_forwarded_traffic"):
                    return leg.halt("not_forwarded", f"{target.name} refuses it: the peering {back.values.get('name')} does not accept forwarded traffic, and {src} is not an address of {n.name}", "azure", target.name, [back.address], peering=back)
                leg.note(f"{where} sends {dst} over {r.label} to {target.name}", "azure", n.name, by)
            elif s.role:
                leg.note(f"{where} hands it over inside {n.name}", "azure", n.name, by)
            return "deliver", target, r
        if r.kind == "appliance":
            fw = next(((a, f, fs) for a, f, fs in self.firewalls if ip(a) == ip(r.hop)), None)
            if not fw:
                return leg.halt("appliance", f"{where} sends it to {r.hop} ({r.label}), which is no firewall in this plan", "azure", n.name, by, state="unknown")
            a, f, fs = fw
            if fs is s:
                return leg.halt("loop", f"{where} sends it to itself ({r.label})", "azure", n.name, by, route=r, subnet=s)
            back = next((b for _, b, o in self.links(n) if o is fs.net), None)
            if fs.net is not n and back is None:
                return leg.halt("no_route", f"{where} sends it to the firewall {a}, but {n.name} has no peering with {fs.net.name}", "azure", n.name, by, route=r, subnet=s)
            leg.note(f"{where} sends it to the firewall {f.values.get('name')}: {r.label}", "azure", n.name, by)
            if f.address not in leg.firewalls:
                leg.firewalls.append(f.address)
            if reply:
                if f.address not in guarded:
                    return leg.halt("asymmetric", f"Firewall {f.values.get('name')} drops the reply: it never saw the request", "azure", fs.net.name, by, firewall=f, guarded=list(guarded))
                return "go", fs, "firewall"
            ok, text, address, collection, rule = self.firewall_allows(f, src, dst, port)
            if not ok:
                word = "may drop it" if ok is None else "drops it"
                return leg.halt("firewall", f"Firewall {f.values.get('name')} {word}: {text}", "azure", fs.net.name, [address] if address else [f.address], state="unknown" if ok is None else "blocked", firewall=f, rule=rule)
            leg.note(f"Firewall {f.values.get('name')} lets it through: {text}", "azure", fs.net.name, [address])
            leg.allowed.append((address, collection, rule.get("name")))
            return "go", fs, "firewall"
        if r.kind == "gateway":
            gw = self.gateway_for(n)
            if not gw:
                return leg.halt("no_route", f"{where} sends it to a VPN gateway, but {n.name} has none to use", "azure", n.name, by, route=r, subnet=s)
            fits = [c for c in self.connections(gw[0]) if dst in c[0]]
            if not fits:
                return leg.halt("no_route", f"The VPN gateway {gw[0].values.get('name')} has no connection for {dst}", "azure", gw[1].net.name, [gw[0].address], route=r, subnet=s)
            _, lng, conn = max(fits, key=lambda c: c[0].prefixlen)
            vpn = next((v for v in self.of("aws_vpn_connection") if lng.values.get("gateway_address") and lng.values["gateway_address"] in (v.values.get("tunnel1_address"), v.values.get("tunnel2_address"))), None)
            if not vpn:
                return leg.halt("leaves", f"Leaves through {conn.values.get('name')} to a site that is not in this plan", "azure", gw[1].net.name, [conn.address, lng.address], state="unknown")
            leg.note(f"{where} sends {dst} through the VPN to AWS: {r.label}", "azure", n.name, [*by, conn.address])
            return self._tgw(leg, vpn.values.get("transit_gateway_id"), vpn.values.get("transit_gateway_attachment_id"), dst, src)
        if r.rank == 3 and self.bgp:
            return leg.stop_unsure(f"{where} has no route to {dst} in this plan, but routes learned over BGP are not in a plan", "azure", n.name)
        text = f"{where} drops it: {r.label}" if r.kind == "none" else f"{where} sends it to the internet, where a private address leads nowhere: {r.label}"
        return leg.halt("no_route" if r.kind != "other" else "leaves", text, "azure", n.name, by, state="blocked" if r.kind != "other" else "unknown", route=r, subnet=s)

    def _aws_step(self, leg, s, dst, came):
        n = s.net
        leg.ctx["last"] = s
        if s.address in self.rt_gaps and not inside(dst, n.cidrs):
            return leg.halt("gap", f"{s.name} uses a route table that is not in this plan", "aws", n.name, state="unknown")
        r = max((r for r in self.aws_routes(s) if dst in r.prefix), key=lambda r: (r.prefix.prefixlen, -r.rank), default=None)
        if r is None:
            known = s.address in self.aws_rt or n.address in self.main_rt
            text = f"{s.name} has no route to {dst}" if known else f"The route table of {s.name} is not in this plan"
            return leg.halt("no_route", text, "aws", n.name, state="blocked" if known else "unknown", route=None, subnet=s)
        by = [b for b in r.by if b]
        if r.kind == "local":
            return "deliver", n, r
        if r.kind == "tgw":
            a = next((a for a in self.of("aws_ec2_transit_gateway_vpc_attachment") if a.values.get("transit_gateway_id") == r.hop and a.values.get("vpc_id") == n.res.values.get("id")), None)
            if not a:
                return leg.halt("no_route", f"{s.name} sends it to a transit gateway {n.name} is not attached to", "aws", n.name, by, route=r, subnet=s)
            leg.note(f"{s.name} sends it to the transit gateway: {r.label}", "aws", n.name, by)
            return self._tgw(leg, r.hop, a.values.get("id"), dst, None)
        if r.kind == "peering":
            p = self.by_id(r.hop, "aws_vpc_peering_connection")
            ends = [p.values.get("vpc_id"), p.values.get("peer_vpc_id")] if p else []
            other = next((self.by_id(v, "aws_vpc") for v in ends if v != n.res.values.get("id")), None)
            if not other:
                return leg.halt("leaves", f"{s.name} sends it over a VPC peering that is not in this plan", "aws", n.name, by, state="unknown")
            target = self.nets[other.address]
            leg.note(f"{s.name} sends it over the VPC peering to {target.name}", "aws", n.name, by)
            return "deliver", target, r
        if r.kind == "internet":
            return leg.halt("no_route", f"{s.name} sends it to the internet, where a private address leads nowhere: {r.label}", "aws", n.name, by, route=r, subnet=s)
        return leg.halt("leaves", f"{s.name} sends it somewhere this check does not follow: {r.label}", "aws", n.name, by, state="unknown")

    def _tgw(self, leg, tgw_id, attachment, dst, src):
        tgw = self.by_id(tgw_id, "aws_ec2_transit_gateway")
        if not tgw:
            return leg.halt("leaves", "Reaches a VPN end or transit gateway that is not in this plan", "aws", "AWS", state="unknown")
        name = (tgw.values.get("tags") or {}).get("Name") or tgw.address
        table = self.tgw_table_for(tgw, attachment)
        r = max((r for r in self.tgw_routes(tgw, table) if dst in r.prefix), key=lambda r: (r.prefix.prefixlen, -r.rank), default=None) if table else None
        ctx = {"tgw": tgw, "table": table, "route": r, "attachment": attachment}
        if r is None and self.bgp:
            return leg.stop_unsure(f"Transit gateway {name} has no route to {dst} in this plan, but routes learned over BGP are not in a plan", "aws", name)
        if r is None:
            return leg.halt("tgw", f"Transit gateway {name} has no route to {dst}", "aws", name, [tgw.address], **ctx)
        if r.kind == "none":
            return leg.halt("tgw", f"Transit gateway {name} drops it: {r.label} is a blackhole", "aws", name, r.by, **ctx)
        if r.hop == attachment:
            return leg.halt("tgw", f"Transit gateway {name} sends it straight back where it came from: {r.label} beats the wider one", "aws", name, r.by, **ctx)
        a = self.by_id(r.hop, "aws_ec2_transit_gateway_vpc_attachment")
        vpc = self.by_id(a.values.get("vpc_id"), "aws_vpc") if a else None
        if vpc:
            target = self.nets[vpc.address]
            if not inside(dst, target.cidrs):
                return leg.halt("leaves", f"Transit gateway {name} sends it through {target.name}, which this check does not follow", "aws", name, r.by, state="unknown")
            leg.note(f"Transit gateway {name} sends it to {target.name}: {r.label}", "aws", name, r.by)
            return "deliver", target, r
        vpn = next((v for v in self.of("aws_vpn_connection") if v.values.get("transit_gateway_attachment_id") == r.hop), None)
        cgw = self.by_id(vpn.values.get("customer_gateway_id"), "aws_customer_gateway") if vpn else None
        pip = next((p for p in self.of("azurerm_public_ip") if cgw and p.values.get("ip_address") == cgw.values.get("ip_address")), None)
        for g in self.of("azurerm_virtual_network_gateway"):
            for c in many(g.values.get("ip_configuration")):
                if pip and low(c.get("public_ip_address_id")) == low(pip.values.get("id")):
                    s = self.subnet_ids.get(low(c.get("subnet_id")))
                    if s and any(lng.values.get("gateway_address") in (vpn.values.get("tunnel1_address"), vpn.values.get("tunnel2_address")) for _, lng, _ in self.connections(g)):
                        leg.note(f"Transit gateway {name} sends it through the VPN to Azure: {r.label}", "aws", name, [*r.by, vpn.address])
                        return "go", s, "vpn"
        return leg.halt("leaves", f"Transit gateway {name} sends it to a site that is not in this plan", "aws", name, r.by, state="unknown")


def same_group(a: Res, b: Res) -> bool:
    """Two Azure resources of the same name can live in two resource groups."""
    return low(a.values.get("resource_group_name")) == low(b.values.get("resource_group_name"))


def policy_text(subnet: dict) -> str:
    return "cover routes only" if low(subnet.get("private_endpoint_network_policies")) == "routetableenabled" else "are off"


def prefixes(values) -> list:
    return [p for p in (net(v) for v in many(values)) if p]


def inside(a, cidrs) -> bool:
    return any(a in c for c in cidrs)


def port_in(port, ranges) -> bool:
    for x in ranges:
        x = str(x)
        if x == "*":
            return True
        lo, _, hi = x.partition("-")
        if lo.strip().isdigit() and int(lo) <= port <= int(hi or lo):
            return True
    return False


def join(a: Leg, b: Leg) -> Leg:
    b.hops = a.hops + b.hops
    return b
