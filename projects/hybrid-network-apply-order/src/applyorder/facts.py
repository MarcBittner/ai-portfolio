"""Turns resources into small facts ("this route table sends 10.30.0.0/16 to that gateway").

Each fact knows which step adds it and which step removes it, so the network at any point of the
night is the set of facts whose steps have or have not run.
"""

from dataclasses import dataclass
from functools import lru_cache
from ipaddress import ip_network

from .plan import InputError


@lru_cache(4096)
def net(text):
    try:
        return ip_network(str(text).strip(), strict=False)
    except ValueError:
        raise InputError(f"{text!r} is not an address range") from None


@dataclass(frozen=True)
class Fact:
    kind: str
    data: tuple
    source: str  # the resource it comes from, for the reader


def _ports(low, high, proto):
    if str(proto) in ("-1", "all", "*") or low in (None, -1) or (low == 0 and high == 0):
        return (0, 65535)
    return (int(low), int(high if high is not None else low))


PROTO = {"6": "tcp", "17": "udp", "1": "icmp", "-1": "any", "all": "any", "*": "any"}


def _proto(value):
    text = str(value).lower()
    return PROTO.get(text, text)


def _az_ports(values):
    out = []
    for v in values:
        if v in (None, ""):
            continue
        if v == "*":
            out.append((0, 65535))
        else:
            low, _, high = str(v).partition("-")
            out.append((int(low), int(high or low)))
    return tuple(out)


def _some(*groups):
    """Azure keeps one value in `x` or several in `xs`."""
    return tuple(v for g in groups for v in (g if isinstance(g, list) else [g]) if v)


# ---- one reader per resource type; each yields (kind, data)


def aws_vpc(w, r, side, v):
    cidrs = tuple(c for c in [v.get("cidr_block")] if c)
    yield "vpc", (r.id, cidrs)


def aws_vpc_ipv4_cidr_block_association(w, r, side, v):
    yield "vpc", (w.link(r, side, "vpc_id"), (v["cidr_block"],))


def aws_subnet(w, r, side, v):
    if v.get("cidr_block"):
        yield "aws_subnet", (r.id, w.link(r, side, "vpc_id"), v["cidr_block"])


def aws_route_table_association(w, r, side, v):
    subnet = w.link(r, side, "subnet_id")
    if subnet:
        yield "aws_subnet_rt", (subnet, w.link(r, side, "route_table_id"))


def aws_main_route_table_association(w, r, side, v):
    yield "main_rt", (w.link(r, side, "vpc_id"), w.link(r, side, "route_table_id"))


AWS_TARGETS = ("transit_gateway_id", "gateway_id", "nat_gateway_id", "vpc_peering_connection_id", "network_interface_id", "vpc_endpoint_id", "egress_only_gateway_id")


def aws_route(w, r, side, v):
    if v.get("destination_cidr_block"):
        target = next(((a, t) for a in AWS_TARGETS if (t := w.link(r, side, a))), ("nothing", None))
        yield "aws_route", (w.link(r, side, "route_table_id"), v["destination_cidr_block"], *target)


def aws_route_table(w, r, side, v):
    for block in w.blocks(r, side, "route"):
        if block[0].get("cidr_block"):
            target = next(((a, t) for a in AWS_TARGETS if (t := w.block_link(r, a, block))), ("nothing", None))
            yield "aws_route", (w.alias.get(r.id, r.id), block[0]["cidr_block"], *target)


def aws_ec2_transit_gateway(w, r, side, v):
    yield "tgw", (r.id, v.get("default_route_table_association") != "disable", v.get("default_route_table_propagation") != "disable")


def aws_ec2_transit_gateway_vpc_attachment(w, r, side, v):
    yield (
        "attach_vpc",
        (r.id, w.link(r, side, "transit_gateway_id"), w.link(r, side, "vpc_id"), v.get("transit_gateway_default_route_table_association") is not False,
         v.get("transit_gateway_default_route_table_propagation") is not False),
    )  # fmt: skip


def aws_vpn_connection(w, r, side, v):
    yield "vpn", (r.id, w.link(r, side, "transit_gateway_id"))


def aws_ec2_transit_gateway_route_table_association(w, r, side, v):
    yield "tgw_assoc", (w.link(r, side, "transit_gateway_attachment_id"), w.link(r, side, "transit_gateway_route_table_id"))


def aws_ec2_transit_gateway_route_table_propagation(w, r, side, v):
    yield "tgw_prop", (w.link(r, side, "transit_gateway_attachment_id"), w.link(r, side, "transit_gateway_route_table_id"))


def aws_ec2_transit_gateway_route(w, r, side, v):
    target = None if v.get("blackhole") else w.link(r, side, "transit_gateway_attachment_id")
    yield "tgw_route", (w.link(r, side, "transit_gateway_route_table_id"), v["destination_cidr_block"], target)


def aws_instance(w, r, side, v):
    if v.get("private_ip"):
        yield "eni", (v["private_ip"], tuple(w.links(r, side, "vpc_security_group_ids")))


def aws_network_interface(w, r, side, v):
    for ip in v.get("private_ips") or _some(v.get("private_ip")):
        yield "eni", (ip, tuple(w.links(r, side, "security_groups")))


def _sg_rule(sg, way, proto, low, high, sources):
    for source in sources:
        if source:
            yield "sg_rule", (sg, way, _proto(proto), _ports(low, high, proto), source)


def _standalone(way):
    def read(w, r, side, v):
        peer = w.link(r, side, "referenced_security_group_id")
        yield from _sg_rule(w.link(r, side, "security_group_id"), way, v.get("ip_protocol"), v.get("from_port"), v.get("to_port"), [v.get("cidr_ipv4"), peer])

    return read


def aws_security_group_rule(w, r, side, v):
    way = "in" if v.get("type") == "ingress" else "out"
    sg = w.link(r, side, "security_group_id")
    sources = [*(v.get("cidr_blocks") or []), w.link(r, side, "source_security_group_id"), sg if v.get("self") else None]
    yield from _sg_rule(sg, way, v.get("protocol"), v.get("from_port"), v.get("to_port"), sources)


def aws_security_group(w, r, side, v):
    for way, attr in (("in", "ingress"), ("out", "egress")):
        for row, unknown, expr in w.blocks(r, side, attr):
            groups = [w.ids.get(str(g).lower(), str(g)) for g in row.get("security_groups") or [] if g]
            if unknown.get("security_groups") is True or any(unknown.get("security_groups") or []):
                groups += [w.plans[r.workspace].resources[a].id for a, _ in w.plans[r.workspace].follow((expr.get("security_groups") or {}).get("references") or [], r)]
            sources = [*(row.get("cidr_blocks") or []), *groups, r.id if row.get("self") else None]
            yield from _sg_rule(r.id, way, row.get("protocol"), row.get("from_port"), row.get("to_port"), sources)


def aws_network_acl(w, r, side, v):
    for subnet in w.links(r, side, "subnet_ids") if (r.written is None or "subnet_ids" in r.written) else []:
        yield "nacl_subnet", (r.id, subnet)
    for egress, attr in ((False, "ingress"), (True, "egress")):
        for row, _, _ in w.blocks(r, side, attr):
            if row.get("cidr_block"):
                yield "nacl_rule", (r.id, egress, int(row["rule_no"]), _proto(row["protocol"]), _ports(row["from_port"], row["to_port"], row["protocol"]), row["cidr_block"], row["action"] == "allow")


def aws_network_acl_association(w, r, side, v):
    yield "nacl_subnet", (w.link(r, side, "network_acl_id"), w.link(r, side, "subnet_id"))


def aws_network_acl_rule(w, r, side, v):
    if v.get("cidr_block"):
        ports = _ports(v.get("from_port"), v.get("to_port"), v["protocol"])
        yield "nacl_rule", (w.link(r, side, "network_acl_id"), bool(v.get("egress")), int(v["rule_number"]), _proto(v["protocol"]), ports, v["cidr_block"], v["rule_action"] == "allow")


def azurerm_virtual_network(w, r, side, v):
    yield "vnet", (r.id, tuple(v.get("address_space") or []))


def azurerm_subnet(w, r, side, v):
    vnet = w.link(r, side, "virtual_network_id") if v.get("virtual_network_id") else w.named(r, side, "virtual_network_name", "azurerm_virtual_network")
    for cidr in v.get("address_prefixes") or []:
        yield "az_subnet", (r.id, vnet, cidr)


def azurerm_subnet_route_table_association(w, r, side, v):
    yield "az_subnet_rt", (w.link(r, side, "subnet_id"), w.link(r, side, "route_table_id"))


def azurerm_route_table(w, r, side, v):
    learns = v.get("bgp_route_propagation_enabled")
    yield "az_rt", (r.id, learns if learns is not None else not v.get("disable_bgp_route_propagation"))
    for row, _, _ in w.blocks(r, side, "route"):
        yield "az_route", (r.id, row["address_prefix"], row["next_hop_type"])


def azurerm_route(w, r, side, v):
    yield "az_route", (w.named(r, side, "route_table_name", "azurerm_route_table"), v["address_prefix"], v["next_hop_type"])


def azurerm_subnet_network_security_group_association(w, r, side, v):
    yield "nsg_on", (w.link(r, side, "network_security_group_id"), w.link(r, side, "subnet_id"))


def azurerm_network_interface_security_group_association(w, r, side, v):
    yield "nsg_on", (w.link(r, side, "network_security_group_id"), w.link(r, side, "network_interface_id"))


def azurerm_network_interface(w, r, side, v):
    for row in v.get("ip_configuration") or []:
        if row.get("private_ip_address"):
            yield "nic", (r.id, row["private_ip_address"])


def _nsg_rule(nsg, row):
    yield (
        "nsg_rule",
        (nsg, row["direction"].lower() == "inbound", int(row["priority"]), row["access"].lower() == "allow", _proto(row["protocol"]), row["name"],
         _some(row.get("source_address_prefix"), row.get("source_address_prefixes")), _some(row.get("destination_address_prefix"), row.get("destination_address_prefixes")),
         _az_ports(_some(row.get("destination_port_range"), row.get("destination_port_ranges")))),
    )  # fmt: skip


def azurerm_network_security_rule(w, r, side, v):
    yield from _nsg_rule(w.named(r, side, "network_security_group_name", "azurerm_network_security_group"), v)


def azurerm_network_security_group(w, r, side, v):
    for row, _, _ in w.blocks(r, side, "security_rule"):
        yield from _nsg_rule(r.id, row)


def azurerm_virtual_network_gateway(w, r, side, v):
    for n, _ in enumerate(v.get("ip_configuration") or []):
        block = (v["ip_configuration"][n], *_nested(r, side, "ip_configuration", n))
        subnet = w.block_link(r, "subnet_id", block)
        if subnet:
            yield "vgw", (r.id, subnet)


def _nested(r, side, attr, n):
    unknown = r.unknown.get(attr) if side == "after" else None
    exprs = (r.written or {}).get(attr)
    return (
        unknown[n] if isinstance(unknown, list) and n < len(unknown) and isinstance(unknown[n], dict) else {},
        exprs[n] if isinstance(exprs, list) and n < len(exprs) else {},
    )


def azurerm_virtual_network_gateway_connection(w, r, side, v):
    if v.get("type", "IPsec").lower() == "ipsec":
        yield "conn", (r.id, w.link(r, side, "virtual_network_gateway_id"), w.link(r, side, "local_network_gateway_id"))


def azurerm_local_network_gateway(w, r, side, v):
    for cidr in v.get("address_space") or []:
        yield "lng", (r.id, cidr)


READERS = {name: f for name, f in list(globals().items()) if name.startswith(("aws_", "azurerm_")) and callable(f)}
READERS |= {"aws_default_route_table": aws_route_table, "aws_vpc_security_group_ingress_rule": _standalone("in"), "aws_vpc_security_group_egress_rule": _standalone("out")}
# Changing one of these alone never moves a packet: the resources that use them are read instead.
QUIET = {"aws_customer_gateway", "azurerm_public_ip", "azurerm_resource_group"}


def read(world, r, side):
    values = getattr(r, side)
    if not values or r.type not in READERS:
        return []
    try:
        return [Fact(kind, data, r.id) for kind, data in READERS[r.type](world, r, side, values)]
    except (KeyError, TypeError, ValueError, AttributeError) as err:
        if isinstance(err, InputError):
            raise
        world.unread[r.id] = f"its values could not be read ({type(err).__name__}: {err})"
        return []
