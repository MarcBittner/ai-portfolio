"""Rules on small plans, each written by hand in the shape Terraform prints."""

import random

import pytest

from applyorder.model import build
from applyorder.order import score, solve
from applyorder.plan import InputError
from applyorder.sample import load


def plan(*resources):
    """Each resource: (address, action, before, after, unknown, refs[, prior dependencies])."""
    changes, config, prior = [], [], []
    for address, action, before, after, unknown, refs, *old in resources:
        kind, name = address.split(".")
        changes.append({"address": address, "mode": "managed", "type": kind, "name": name, "change": {"actions": action, "before": before, "after": after, "after_unknown": unknown}})
        if after is not None:
            expr = {k: {"references": [v, ".".join(v.split(".")[:2])]} for k, v in refs.items()}
            config.append({"address": address, "mode": "managed", "type": kind, "name": name, "expressions": expr})
        if before is not None:
            prior.append({"address": address, "depends_on": old[0] if old else []})
    return {"resource_changes": changes, "configuration": {"root_module": {"resources": config}}, "prior_state": {"values": {"root_module": {"resources": prior}}}}


def same(address, values):
    return (address, ["no-op"], values, values, {}, {})


def vpc(*extra, sg_ids=("sg-1",)):
    """Two subnets in one VPC, both on the main route table."""
    return plan(
        same("aws_vpc.v", {"id": "vpc-1", "cidr_block": "10.0.0.0/16", "main_route_table_id": "rtb-main"}),
        same("aws_subnet.a", {"id": "subnet-a", "vpc_id": "vpc-1", "cidr_block": "10.0.1.0/24"}),
        same("aws_subnet.b", {"id": "subnet-b", "vpc_id": "vpc-1", "cidr_block": "10.0.2.0/24"}),
        same("aws_security_group.s", {"id": "sg-1", "ingress": [{"cidr_blocks": ["10.0.0.0/8"], "from_port": 443, "to_port": 443, "protocol": "tcp", "security_groups": [], "self": False}]}),
        same("aws_instance.b", {"id": "i-1", "private_ip": "10.0.2.5", "vpc_security_group_ids": list(sg_ids)}),
        *extra,
    )


FLOW = "flows:\n  - {name: web, from: 10.0.1.5, to: 10.0.2.5, port: 443}\n"
RULE = {"id": "sgr-1", "security_group_id": "sg-1", "cidr_ipv4": "10.0.0.0/8", "ip_protocol": "tcp", "from_port": 443, "to_port": 443}


def one(model, state):
    return model.trace(model.flows[0].name, state)


def test_a_rule_copied_into_the_group_by_refresh_does_not_hide_its_removal():
    m = build({"aws": vpc(("aws_vpc_security_group_ingress_rule.r", ["delete"], RULE, None, {}, {}))}, FLOW)
    assert one(m, m.start).up
    assert one(m, m.end).code == "denied"


def nacl(n, egress, low, high, action="allow"):
    return {"id": f"n{n}{egress}", "network_acl_id": "acl-1", "protocol": "tcp", "rule_number": n, "egress": egress, "rule_action": action, "cidr_block": "10.0.0.0/8",
            "from_port": low, "to_port": high}  # fmt: skip


@pytest.mark.parametrize("reply_from, up", [(1024, True), (32768, True), (49152, False)])
def test_a_network_acl_must_let_every_reply_port_out(reply_from, up):
    acl = [
        same("aws_network_acl.n", {"id": "acl-1"}),
        same("aws_network_acl_association.n", {"id": "x", "network_acl_id": "acl-1", "subnet_id": "subnet-b"}),
        same("aws_network_acl_rule.in", nacl(100, False, 443, 443)),
        same("aws_network_acl_rule.out", nacl(100, True, reply_from, 65535)),
        same("aws_vpc_security_group_ingress_rule.r", RULE),
    ]
    m = build({"aws": vpc(*acl)}, FLOW)
    assert one(m, m.start).up is up


def test_a_replace_drops_traffic_only_when_the_old_one_goes_first():
    after = {**RULE, "cidr_ipv4": "10.0.0.0/16"}
    for actions, down in ((["delete", "create"], 1), (["create", "delete"], 0)):
        m = build({"aws": vpc(("aws_vpc_security_group_ingress_rule.r", actions, RULE, {k: v for k, v in after.items() if k != "id"}, {"id": True}, {}))}, FLOW)
        assert solve(m).down["web"] == down
    m = build({"aws": vpc(("aws_vpc_security_group_ingress_rule.r", ["delete", "create"], RULE, after, {}, {}))}, FLOW)
    (edit,) = m.edits()
    assert edit.id.startswith("first:") and "create_before_destroy" in edit.code


def test_a_security_group_nobody_showed_us_is_named_not_guessed():
    m = build({"aws": vpc(same("aws_vpc_security_group_ingress_rule.r", RULE), sg_ids=("sg-elsewhere",))}, FLOW)
    assert any("sg-elsewhere" in line for line in m.blind_spots())


NET = {"resource_group_name": "rg"}


def vnet(*extra):
    return plan(
        same("azurerm_virtual_network.v", {**NET, "id": "/v", "name": "v", "address_space": ["10.3.0.0/16"]}),
        same("azurerm_subnet.app", {**NET, "id": "/v/app", "name": "app", "virtual_network_name": "v", "address_prefixes": ["10.3.1.0/24"]}),
        same("azurerm_subnet.gw", {**NET, "id": "/v/gw", "name": "GatewaySubnet", "virtual_network_name": "v", "address_prefixes": ["10.3.255.0/27"]}),
        same("azurerm_virtual_network_gateway.g", {**NET, "id": "/g", "name": "g", "ip_configuration": [{"subnet_id": "/v/gw"}]}),
        same("azurerm_local_network_gateway.dc", {**NET, "id": "/l", "name": "l", "address_space": ["10.1.0.0/16"]}),
        same("azurerm_virtual_network_gateway_connection.dc", {**NET, "id": "/c", "name": "c", "type": "IPsec", "virtual_network_gateway_id": "/g", "local_network_gateway_id": "/l"}),
        *extra,
    )


SITE = """
site: {name: Office, prefixes: [10.1.0.0/16], routes: [{to: 10.3.0.0/16, tunnel: t}], firewall: [{name: all, from: 0.0.0.0/0, to: 0.0.0.0/0}]}
tunnels: {t: [site, azurerm_virtual_network_gateway_connection.dc]}
flows: [{name: web, from: 10.1.0.5, to: 10.3.1.5, port: 443}]
"""


def nsg_rule(n, access, source):
    return {**NET, "id": f"/n/{n}", "name": f"r{n}", "network_security_group_name": "n", "priority": n, "direction": "Inbound", "access": access, "protocol": "Tcp",
            "source_address_prefix": source, "destination_address_prefix": "*", "destination_port_range": "443"}  # fmt: skip


@pytest.mark.parametrize(
    "rules, up",
    [
        ([], True),  # Azure's default lets in the VirtualNetwork tag, which covers ranges behind the gateway
        ([nsg_rule(200, "Allow", "10.1.0.0/16"), nsg_rule(100, "Deny", "*")], False),
        ([nsg_rule(100, "Allow", "VirtualNetwork"), nsg_rule(200, "Deny", "*")], True),
        ([nsg_rule(100, "Allow", "Internet"), nsg_rule(200, "Deny", "*")], False),
    ],
)
def test_azure_rules_by_priority_and_tag(rules, up):
    on = [same("azurerm_network_security_group.n", {**NET, "id": "/n", "name": "n"}),
          same("azurerm_subnet_network_security_group_association.n", {"id": "/v/app", "subnet_id": "/v/app", "network_security_group_id": "/n"})]  # fmt: skip
    m = build({"azure": vnet(*on, *(same(f"azurerm_network_security_rule.r{n}", r) for n, r in enumerate(rules)))}, SITE)
    assert one(m, m.start).up is up


def test_a_route_table_that_refuses_gateway_routes_cuts_the_office_off():
    table = {**NET, "id": "/rt", "name": "rt", "bgp_route_propagation_enabled": False}
    link = {"subnet_id": "/v/app", "route_table_id": "/rt"}
    m = build({"azure": vnet(same("azurerm_route_table.rt", table), ("azurerm_subnet_route_table_association.x", ["create"], None, link, {"id": True}, {}))}, SITE)
    assert one(m, m.start).up
    assert "The reply is lost" in one(m, m.end).reason


def test_references_are_followed_through_modules():
    """The subnet in module.net takes its VPC from a variable, which the root fills from module.base's output."""
    doc = plan(same("aws_vpc.v", {"id": "x"}))
    values = {"cidr_block": "10.0.0.0/16"}
    doc["resource_changes"] = [
        {"address": "module.base.aws_vpc.v", "mode": "managed", "type": "aws_vpc", "change": {"actions": ["create"], "before": None, "after": values, "after_unknown": {"id": True}}},
        *({"address": f'module.net.aws_subnet.s["{k}"]', "mode": "managed", "type": "aws_subnet", "index": k,
           "change": {"actions": ["create"], "before": None, "after": {"cidr_block": c}, "after_unknown": {"id": True, "vpc_id": True}}} for k, c in (("a", "10.0.1.0/24"), ("b", "10.0.2.0/24"))),
    ]  # fmt: skip
    doc["configuration"] = {"root_module": {"module_calls": {
        "base": {"module": {"resources": [{"address": "aws_vpc.v", "expressions": {}}],
                            "outputs": {"vpc_id": {"expression": {"references": ["aws_vpc.v.id", "aws_vpc.v"]}}}}},
        "net": {"expressions": {"vpc": {"references": ["module.base.vpc_id", "module.base"]}},
                "module": {"resources": [{"address": "aws_subnet.s", "expressions": {"vpc_id": {"references": ["var.vpc"]}}}]}},
    }}}  # fmt: skip
    m = build({"aws": doc}, FLOW)
    assert one(m, m.end).up and not one(m, m.start).up
    assert all(m.before_mask[m.bit[f'aws:module.net.aws_subnet.s["{k}"]']] == 1 << m.bit["aws:module.base.aws_vpc.v"] for k in "ab")


def test_no_legal_order_beats_the_one_it_finds():
    plans, site = load()
    m = build(plans, site)
    best = solve(m)
    rng = random.Random(1)
    for _ in range(400):
        done, ids = 0, []
        while len(ids) < len(m.changes):
            n = rng.choice([n for n in range(len(m.changes)) if not done >> n & 1 and m.before_mask[n] & ~done == 0])
            done |= 1 << n
            ids.append(m.changes[n].id)
        other = score(m, ids).down
        strict = [f.name for f in m.flows if not f.allowed]
        assert (sum(best.down[n] for n in strict), sum(best.down.values())) <= (sum(other[n] for n in strict), sum(other.values()))


def test_bypass_does_not_replace_the_firewall_rules():
    plans, site = load()
    edits = ["split:aws:aws_ec2_transit_gateway_route.to_azure", "bypass:10.20.0.0/16|10.30.0.0/16"]
    m = build(plans, site, edits)
    state = m.after_steps(["azure:azurerm_virtual_network_gateway_connection.aws", "aws:aws_ec2_transit_gateway_route_table_association.azure", edits[1] + ":on"])
    assert m.trace("Booking app to SQL", state).up
    state = (state[0] | 1 << m.bit["site:1"], -1)
    assert m.trace("Booking app to SQL", state).code == "denied"


@pytest.mark.parametrize(
    "plans, site, words",
    [
        ({}, FLOW, "No plan"),
        ({"aws": []}, FLOW, "not a JSON object"),
        ({"aws": {"format_version": "1.0", "values": {}}}, FLOW, "is not a plan"),
        ({"aws": {"resource_changes": [{"mode": "managed"}], "configuration": {}}}, FLOW, "shape Terraform writes"),
        ({"site": vpc()}, FLOW, "workspace name"),
        ({"aws": vpc()}, "flows: [", "not valid YAML"),
        ({"aws": vpc()}, "just words", "must have the parts"),
        ({"aws": vpc()}, "site: {name: x}", "lists no flows"),
        ({"aws": vpc()}, "flows: [{name: a, from: 10.0.1.0/24, to: 10.0.2.5, port: 1}]", "not a single IP"),
        ({"aws": vpc()}, "flows: [{name: a, from: 10.0.1.5, to: 10.0.2.5}]", "'port' is missing"),
        ({"aws": vpc()}, FLOW + "tunnels: {t: [site, aws_vpn_connection.nope]}", "none of the plans"),
        ({"aws": vpc()}, FLOW + "site: {changes: [{name: x, minutes: .nan}]}", "minutes must be"),
        ({"aws": vpc(same("aws_subnet.c", {"id": "c", "cidr_block": 7, "vpc_id": {"a": 1}}))}, "flows: [{name: a, from: 1.1.1.1, to: 10.0.2.5, port: .inf}]", "wrong kind|could not be read"),
        ({"aws": vpc()}, FLOW + "site: {prefixes: [10.300.0.0/16]}", "not an address range"),
    ],
)
def test_bad_input_is_explained(plans, site, words):
    with pytest.raises(InputError, match=words):
        build(plans, site)
