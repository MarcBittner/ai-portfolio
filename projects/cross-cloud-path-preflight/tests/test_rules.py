"""One small network per routing or filter rule, with the answer worked out on paper first."""

import copy

import pytest

from pathcheck.check import ask, findings
from pathcheck.network import Estate
from pathcheck.plan import Res


def estate(*rows):
    return Estate({f"{t}.{n}": Res(t, f"{t}.{n}", {"id": f"{t}.{n}", "name": n, "resource_group_name": "rg", **copy.deepcopy(v)}) for t, n, v in rows})


def vnet(name, cidr, **v):
    return ("azurerm_virtual_network", name, {"address_space": [cidr], **v})


def subnet(name, of, cidr, **v):
    return ("azurerm_subnet", name, {"virtual_network_name": of, "address_prefixes": [cidr], **v})


def peer(a, b, **v):
    return ("azurerm_virtual_network_peering", f"{a}-{b}", {"virtual_network_name": a, "remote_virtual_network_id": f"azurerm_virtual_network.{b}", "allow_forwarded_traffic": True, **v})


def table(name, subnets, *routes, **v):
    rows = [{"name": f"r{i}", "address_prefix": p, "next_hop_type": h, "next_hop_in_ip_address": a} for i, (p, h, a) in enumerate(routes)]
    return [
        ("azurerm_route_table", name, {"route": rows, **v}),
        *[("azurerm_subnet_route_table_association", f"{name}-{s}", {"subnet_id": f"azurerm_subnet.{s}", "route_table_id": f"azurerm_route_table.{name}"}) for s in subnets],
    ]


def firewall(*rules):
    """A firewall at 10.0.1.4 in vnet hub, with (source, target, port) rules."""
    rows = [{"name": f"f{i}", "protocols": ["TCP"], "source_addresses": [a], "destination_addresses": [b], "destination_ports": [p]} for i, (a, b, p) in enumerate(rules)]
    return [
        subnet("AzureFirewallSubnet", "hub", "10.0.1.0/24"),
        ("azurerm_firewall_policy", "p", {"id": "pol"}),
        ("azurerm_firewall", "fw", {"firewall_policy_id": "pol", "ip_configuration": [{"subnet_id": "azurerm_subnet.AzureFirewallSubnet", "private_ip_address": "10.0.1.4"}]}),
        ("azurerm_firewall_policy_rule_collection_group", "g", {"firewall_policy_id": "pol", "priority": 100, "network_rule_collection": [{"name": "c", "priority": 100, "action": "Allow", "rule": rows}]}),
    ]


SPOKES = [vnet("hub", "10.0.0.0/16"), vnet("a", "10.1.0.0/16"), vnet("b", "10.2.0.0/16"), subnet("a1", "a", "10.1.1.0/24"), subnet("b1", "b", "10.2.1.0/24")]
PEERED = [peer("hub", "a"), peer("a", "hub"), peer("hub", "b"), peer("b", "hub")]
TO_FW = ("0.0.0.0/0", "VirtualAppliance", "10.0.1.4")


def go(e, a="azurerm_subnet.a1", b="azurerm_subnet.b1", port=443, want="open"):
    return ask(e, {"from": [a], "to": b, "port": port, "want": want})


def last(answer):
    s = answer.samples[0]
    leg = s.request if s.request.state != "open" else s.reply
    return leg.code, leg.hops[-1].text


def test_peering_is_not_passed_on_through_the_hub():
    r = go(estate(*SPOKES, *PEERED))
    assert r.state == "closed" and last(r)[0] == "no_route"


def test_peering_needs_both_halves():
    rows = [vnet("a", "10.1.0.0/16"), vnet("b", "10.2.0.0/16"), subnet("a1", "a", "10.1.1.0/24"), subnet("b1", "b", "10.2.1.0/24"), peer("a", "b")]
    assert go(estate(*rows)).state == "closed"
    assert go(estate(*rows, peer("b", "a"))).state == "open"


def test_spokes_meet_through_the_firewall_when_both_send_to_it():
    e = estate(*SPOKES, *PEERED, *firewall(("10.1.0.0/16", "10.2.0.0/16", "443")), *table("rt", ["a1", "b1"], TO_FW))
    assert go(e).state == "open"
    assert go(e, port=22).state == "closed"
    assert go(e, a="azurerm_subnet.b1", b="azurerm_subnet.a1").state == "closed"


def test_reply_that_goes_around_the_firewall_breaks_the_connection():
    direct = [peer("a", "b"), peer("b", "a")]
    both = [*SPOKES, *PEERED, *direct, *firewall(("10.1.0.0/16", "10.2.0.0/16", "443"))]
    one_way = estate(*both, *table("rt", ["a1"], ("10.2.0.0/16", "VirtualAppliance", "10.0.1.4")))
    r = go(one_way)
    assert r.state == "closed" and last(r)[0] == "asymmetric_back"
    assert go(estate(*both)).state == "open"


def test_reply_through_a_firewall_that_never_saw_the_request_is_dropped():
    e = estate(*SPOKES, *PEERED, peer("a", "b"), peer("b", "a"), *firewall(("*", "*", "*")), *table("rt", ["b1"], ("10.1.0.0/16", "VirtualAppliance", "10.0.1.4")))
    assert last(go(e))[0] == "asymmetric"


def test_forwarded_traffic_must_be_accepted_by_the_far_side():
    peers = [*PEERED[:3], peer("b", "hub", allow_forwarded_traffic=False)]
    r = go(estate(*SPOKES, *peers, *firewall(("*", "*", "*")), *table("rt", ["a1", "b1"], TO_FW)))
    assert last(r)[0] == "not_forwarded"


def test_user_route_wins_at_equal_length_and_the_longer_prefix_wins_over_it():
    rows = [vnet("a", "10.1.0.0/16"), vnet("b", "10.2.0.0/16"), subnet("a1", "a", "10.1.1.0/24"), subnet("b1", "b", "10.2.1.0/24"), peer("a", "b"), peer("b", "a")]
    assert go(estate(*rows, *table("rt", ["a1"], ("10.2.0.0/16", "None", None)))).state == "closed"
    assert go(estate(*rows, *table("rt", ["a1"], ("10.0.0.0/8", "None", None)))).state == "open"


def nsg(name, of, *rules):
    rows = [{"name": f"n{p}", "priority": p, "direction": "Inbound", "access": acc, "protocol": "Tcp", "source_port_range": "*", "destination_port_range": port, "source_address_prefix": src, "destination_address_prefix": "*"} for p, acc, src, port in rules]
    return [("azurerm_network_security_group", name, {"security_rule": rows}), ("azurerm_subnet_network_security_group_association", name, {"subnet_id": f"azurerm_subnet.{of}", "network_security_group_id": f"azurerm_network_security_group.{name}"})]


ONE = [vnet("a", "10.1.0.0/16"), subnet("a1", "a", "10.1.1.0/24"), subnet("a2", "a", "10.1.2.0/24")]


@pytest.mark.parametrize(
    ("rules", "state"),
    [
        ([], "open"),  # the built-in rule lets the own network in
        ([(200, "Deny", "*", "*")], "closed"),
        ([(300, "Allow", "10.1.1.0/24", "443"), (200, "Deny", "*", "*")], "closed"),
        ([(100, "Allow", "10.1.1.0/24", "443"), (200, "Deny", "*", "*")], "open"),
        ([(100, "Allow", "10.1.1.0/24", "400-450"), (200, "Deny", "*", "*")], "open"),
        ([(100, "Allow", "10.1.1.0/25", "443"), (200, "Deny", "*", "*")], "partly"),  # half of the subnet
    ],
)
def test_security_rules_are_read_in_order_of_priority(rules, state):
    assert go(estate(*ONE, *nsg("g", "a2", *rules)), b="azurerm_subnet.a2").state == state


def test_a_default_route_widens_what_counts_as_the_virtual_network():
    """With 0.0.0.0/0 in the route table of a subnet, AllowVnetInBound lets everything in that arrives."""
    fw = firewall(("*", "*", "*"))
    guard = nsg("g", "b1")
    narrow = estate(*SPOKES, *PEERED, *fw, *guard, *table("x", ["a1"], TO_FW), *table("y", ["b1"], ("10.1.1.0/25", "VirtualAppliance", "10.0.1.4")))
    wide = estate(*SPOKES, *PEERED, *fw, *guard, *table("x", ["a1", "b1"], TO_FW))
    assert go(narrow).state == "partly"
    assert go(wide).state == "open"


def endpoint(policy):
    return [
        vnet("a", "10.1.0.0/16"), subnet("a1", "a", "10.1.1.0/24"), subnet("pe", "a", "10.1.2.0/24", private_endpoint_network_policies=policy),
        ("azurerm_private_endpoint", "db", {"subnet_id": "azurerm_subnet.pe", "ip_configuration": [{"private_ip_address": "10.1.2.10"}], "private_service_connection": [{"private_connection_resource_id": "/x/servers/claims"}], "private_dns_zone_group": [{"private_dns_zone_ids": ["azurerm_private_dns_zone.ours"]}]}),
        *nsg("g", "pe", (100, "Deny", "*", "*")),
        ("azurerm_private_dns_zone", "ours", {"name": "privatelink.database.windows.net"}),
    ]  # fmt: skip


@pytest.mark.parametrize(("policy", "state"), [("Disabled", "open"), ("RouteTableEnabled", "open"), ("NetworkSecurityGroupEnabled", "closed"), ("Enabled", "closed")])
def test_security_group_counts_for_private_endpoints_only_when_switched_on(policy, state):
    assert go(estate(*endpoint(policy)), b="azurerm_private_endpoint.db", port=1433).state == state


def link(name, net, group="rg"):
    return ("azurerm_private_dns_zone_virtual_network_link", name, {"private_dns_zone_name": "privatelink.database.windows.net", "virtual_network_id": f"azurerm_virtual_network.{net}", "resource_group_name": group})


def test_public_name_of_a_private_endpoint():
    rows, name = endpoint("Disabled"), "claims.database.windows.net"
    r = go(estate(*rows), b=name, port=1433)
    assert r.state == "closed" and r.name.code == "dns_public"
    assert go(estate(*rows, link("l", "a")), b=name, port=1433).state == "open"


def test_a_second_zone_of_the_same_name_hides_the_record():
    """The former provider left its own privatelink zone. Linked to it, the network gets no answer at all."""
    other = ("azurerm_private_dns_zone", "theirs", {"name": "privatelink.database.windows.net", "resource_group_name": "rg-old"})
    e = estate(*endpoint("Disabled"), other, link("l", "a", "rg-old"))
    r = go(e, b="claims.database.windows.net", port=1433)
    assert r.state == "closed" and r.name.code == "dns_no_record"
    both = estate(*endpoint("Disabled"), other, link("l", "a", "rg-old"), link("m", "a"))
    assert any(f["level"] == "refused" and "already linked" in f["text"] for f in findings(e, both))


def test_a_closed_path_is_tried_by_address_when_the_name_does_not_resolve():
    r = go(estate(*endpoint("Disabled")), b="claims.database.windows.net", port=1433, want="closed")
    assert r.state == "open"


# ------------------------------------------------------------------ AWS


def vpc(name, cidr):
    return ("aws_vpc", name, {"cidr_block": cidr})


def aws_subnet(name, of, cidr):
    return ("aws_subnet", name, {"vpc_id": f"aws_vpc.{of}", "cidr_block": cidr})


def aws_table(name, sub, of, **route):
    return [("aws_route_table", name, {"vpc_id": f"aws_vpc.{of}", "route": [route] if route else []}), ("aws_route_table_association", name, {"subnet_id": f"aws_subnet.{sub}", "route_table_id": f"aws_route_table.{name}"})]


TGW = [
    vpc("x", "10.5.0.0/16"), vpc("y", "10.6.0.0/16"), aws_subnet("x1", "x", "10.5.1.0/24"), aws_subnet("y1", "y", "10.6.1.0/24"),
    ("aws_ec2_transit_gateway", "t", {"association_default_route_table_id": "main", "propagation_default_route_table_id": "main"}),
    *[("aws_ec2_transit_gateway_vpc_attachment", n, {"transit_gateway_id": "aws_ec2_transit_gateway.t", "vpc_id": f"aws_vpc.{n}"}) for n in "xy"],
    *aws_table("rx", "x1", "x", cidr_block="10.0.0.0/8", transit_gateway_id="aws_ec2_transit_gateway.t"),
]  # fmt: skip
BACK = aws_table("ry", "y1", "y", cidr_block="10.5.0.0/16", transit_gateway_id="aws_ec2_transit_gateway.t")
XY = {"a": "aws_subnet.x1", "b": "aws_subnet.y1"}


def test_transit_gateway_needs_the_way_back_too():
    no_way_back = aws_table("ry", "y1", "y")
    r = go(estate(*TGW, *no_way_back), **XY)
    assert r.state == "closed" and "reply" not in last(r)[1] and last(r)[0] == "no_route"
    assert go(estate(*TGW, *BACK), **XY).state == "open"


def test_a_blackhole_route_that_is_longer_wins():
    hole = ("aws_ec2_transit_gateway_route", "h", {"destination_cidr_block": "10.6.1.0/24", "blackhole": True, "transit_gateway_route_table_id": "main"})
    assert go(estate(*TGW, *BACK, hole), **XY).state == "closed"


def acl(*out_ports):
    rule = {"rule_no": 100, "action": "allow", "protocol": "-1", "cidr_block": "0.0.0.0/0", "from_port": 0, "to_port": 0}
    return ("aws_network_acl", "n", {"subnet_ids": ["aws_subnet.y1"], "ingress": [rule], "egress": [{**rule, "protocol": "tcp", "from_port": a, "to_port": b} for a, b in out_ports]})


def test_network_acl_forgets_the_connection_so_replies_need_the_high_ports():
    assert go(estate(*TGW, *BACK, acl((443, 443))), **XY).state == "closed"
    assert go(estate(*TGW, *BACK, acl((1024, 65535))), **XY).state == "open"


def test_security_group_of_the_target_is_found_by_its_address():
    group = ("aws_security_group", "g", {"vpc_id": "aws_vpc.y", "ingress": [{"protocol": "tcp", "from_port": 22, "to_port": 22, "cidr_blocks": ["10.5.1.0/24"]}]})
    host = ("aws_instance", "h", {"subnet_id": "aws_subnet.y1", "private_ip": "10.6.1.9", "vpc_security_group_ids": ["aws_security_group.g"]})
    e = estate(*TGW, *BACK, group, host)
    assert go(e, a="aws_subnet.x1", b="10.6.1.9", port=22).state == "open"
    assert go(e, a="aws_subnet.x1", b="10.6.1.9", port=443).state == "closed"


def test_a_route_to_something_not_followed_is_reported_as_unknown_not_as_closed():
    rows = [vpc("x", "10.5.0.0/16"), aws_subnet("x1", "x", "10.5.1.0/24"), *aws_table("rx", "x1", "x", cidr_block="10.0.0.0/8", gateway_id="vgw-1")]
    assert go(estate(*rows), a="aws_subnet.x1", b="10.9.0.4").state == "unknown"


def test_no_route_is_only_a_guess_where_bgp_may_bring_one():
    rows = [vnet("a", "10.1.0.0/16"), subnet("a1", "a", "10.1.1.0/24")]
    cn = ("azurerm_virtual_network_gateway_connection", "c", {"virtual_network_gateway_id": "g", "bgp_enabled": True})
    assert go(estate(*rows), b="10.9.0.4").state == "closed"
    assert go(estate(*rows, cn), b="10.9.0.4").state == "unknown"
    vpn = ("aws_vpn_connection", "v", {"transit_gateway_id": "t", "static_routes_only": False})
    assert go(estate(*TGW, vpn), a="aws_subnet.x1", b="10.9.0.4").state == "unknown"


def test_azure_refuses_a_peering_between_overlapping_networks():
    rows = [vnet("hub", "10.0.0.0/16"), vnet("old", "10.0.128.0/17")]
    found = findings(estate(*rows), estate(*rows, peer("hub", "old"), peer("old", "hub")))
    assert sum(f["level"] == "refused" for f in found) == 2


# ------------------------------------------------------------------ gaps: what the plan does not hold is never "closed" or "open"


def test_a_route_table_or_security_group_outside_the_plan_is_a_gap():
    rt = ("azurerm_subnet_route_table_association", "z", {"subnet_id": "azurerm_subnet.a1", "route_table_id": "/x/routeTables/elsewhere"})
    group = ("azurerm_subnet_network_security_group_association", "z", {"subnet_id": "azurerm_subnet.a2", "network_security_group_id": "/x/groups/elsewhere"})
    for row in (rt, group):
        assert go(estate(*ONE, row), b="azurerm_subnet.a2").state == "unknown"


def test_an_aws_route_table_outside_the_plan_is_a_gap_even_with_a_main_table():
    main = ("aws_default_route_table", "m", {"vpc_id": "aws_vpc.x", "route": []})
    rows = [("aws_vpc", "x", {"cidr_block": "10.5.0.0/16", "default_route_table_id": "aws_default_route_table.m"}), aws_subnet("x1", "x", "10.5.1.0/24"), main]
    other = ("aws_route_table_association", "z", {"subnet_id": "aws_subnet.x1", "route_table_id": "rtb-elsewhere"})
    assert go(estate(*rows), a="aws_subnet.x1", b="10.9.0.4").state == "closed"
    assert go(estate(*rows, other), a="aws_subnet.x1", b="10.9.0.4").state == "unknown"


def policy(**v):
    return ("azurerm_firewall_policy", "p", {"id": "pol", **v})


def test_a_parent_firewall_policy_is_read_first_and_is_a_gap_when_it_is_elsewhere():
    rows = [*SPOKES, *PEERED, *[r for r in firewall(("10.1.0.0/16", "10.2.0.0/16", "443")) if r[0] != "azurerm_firewall_policy"], *table("rt", ["a1", "b1"], TO_FW)]
    assert go(estate(*rows, policy())).state == "open"
    assert go(estate(*rows, policy())).state == "open" and go(estate(*rows, policy()), port=22).state == "closed"
    assert go(estate(*rows, policy(base_policy_id="/elsewhere"))).state == "unknown"
    deny = {"name": "no", "protocols": ["TCP"], "source_addresses": ["*"], "destination_addresses": ["*"], "destination_ports": ["443"]}
    parent = [
        ("azurerm_firewall_policy", "parent", {"id": "top"}),
        ("azurerm_firewall_policy_rule_collection_group", "top", {"firewall_policy_id": "top", "priority": 900, "network_rule_collection": [{"name": "t", "priority": 900, "action": "Deny", "rule": [deny]}]}),
    ]
    assert go(estate(*rows, policy(base_policy_id="top"), *parent)).state == "closed"


def test_a_firewall_policy_outside_the_plan_may_hold_more_rules():
    rows = [*SPOKES, *PEERED, *[r for r in firewall(("10.1.0.0/16", "10.2.0.0/16", "443")) if r[0] != "azurerm_firewall_policy"], *table("rt", ["a1", "b1"], TO_FW)]
    assert go(estate(*rows), port=22).state == "unknown"


def test_a_new_private_endpoint_without_an_address_still_ignores_the_security_group():
    rows = [(t, n, {k: v for k, v in x.items() if not (t == "azurerm_private_endpoint" and k == "ip_configuration")}) for t, n, x in endpoint("Disabled")]
    assert go(estate(*rows), b="azurerm_private_endpoint.db", port=1433, want="closed").state == "open"
    named = go(estate(*rows, link("l", "a")), b="claims.database.windows.net", port=1433)
    assert named.state == "unknown", "an address nobody knows yet must not be shown as the answer to a name"


def test_network_acl_does_not_count_inside_one_subnet():
    shut = ("aws_network_acl", "n", {"subnet_ids": ["aws_subnet.y1"], "ingress": [], "egress": []})
    assert go(estate(*TGW, *BACK, shut), a="aws_subnet.y1", b="10.6.1.9").state == "open"
    assert go(estate(*TGW, *BACK, shut), **XY).state == "closed"
