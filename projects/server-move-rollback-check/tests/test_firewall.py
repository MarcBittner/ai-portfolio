"""Security group cases worked out by hand from the documented order: lowest priority number first."""

from ipaddress import ip_address, ip_network

import pytest

from movecheck.firewall import Flow, read_groups

ME, REACH = "10.60.1.4", [ip_network("10.60.0.0/16"), ip_network("10.20.0.0/16")]


def rule(name, priority, access, ports="*", to="*", source="*", direction="Outbound", protocol="Tcp", **more):
    values = {
        "name": name, "priority": priority, "access": access, "direction": direction, "protocol": protocol,
        "source_port_range": "*", "destination_port_range": ports, "source_address_prefix": source,
        "destination_address_prefix": to, "network_security_group_name": "nsg",
    }
    return values | more


def decide(rules, to, port, direction="Outbound", source=ME):
    changes = [
        {"type": "azurerm_network_security_rule", "address": r["name"], "change": {"actions": ["create"], "after": r}}
        for r in rules
    ]
    changes.append({"type": "azurerm_network_security_group", "address": "g",
                    "change": {"actions": ["create"], "after": {"name": "nsg", "security_rule": []}}})
    group = read_groups(changes)["nsg"]
    return group.decide(Flow(direction, ip_address(source), ip_address(to), port), REACH)


def test_lowest_number_wins_whatever_the_order_in_the_file():
    rules = [rule("deny", 4000, "Deny"), rule("sql", 200, "Allow", "1433", "10.20.4.0/24")]
    assert decide(rules, "10.20.4.21", 1433)[:2] == ("Allow", "sql")
    assert decide(rules, "10.20.6.17", 445)[:2] == ("Deny", "deny")
    assert decide(rules, "10.20.5.21", 1433)[:2] == ("Deny", "deny")


def test_without_an_own_rule_the_defaults_of_azure_apply():
    assert decide([], "10.20.6.17", 445)[:2] == ("Allow", "AllowVnetOutBound")
    assert decide([], "203.0.113.40", 443)[:2] == ("Allow", "AllowInternetOutBound")
    assert decide([], "10.99.0.1", 443)[:2] == ("Deny", "DenyAllOutBound")
    assert decide([], ME, 443, "Inbound", "10.20.9.31")[:2] == ("Allow", "AllowVnetInBound")
    assert decide([], ME, 443, "Inbound", "203.0.113.9")[:2] == ("Deny", "DenyAllInBound")


def test_port_ranges_lists_and_tags():
    rules = [
        rule("web", 200, "Allow", None, "10.20.4.0/24", destination_port_ranges=["443", "8000-8100"]),
        rule("net", 210, "Allow", "443", "Internet"),
        rule("deny", 4000, "Deny", protocol="*"),
    ]
    assert decide(rules, "10.20.4.44", 8090)[0] == "Allow"
    assert decide(rules, "10.20.4.44", 8101)[0] == "Deny"
    assert decide(rules, "203.0.113.40", 443)[:2] == ("Allow", "net")
    assert decide(rules, "10.20.6.17", 443)[0] == "Deny"


def test_a_udp_rule_says_nothing_about_tcp():
    assert decide([rule("dns", 200, "Deny", "53", protocol="Udp")], "10.20.4.5", 53)[0] == "Allow"


@pytest.mark.parametrize("unknown", [
    {"destination_address_prefix": "Storage.WestEurope"},
    {"destination_address_prefix": None},
    {"destination_address_prefix": None, "destination_application_security_group_ids": ["x"]},
])
def test_a_rule_that_cannot_be_read_gives_no_verdict_unless_it_makes_no_difference(unknown):
    tagged = rule("storage", 200, "Allow", "443", **unknown)
    assert decide([tagged, rule("deny", 4000, "Deny")], "203.0.113.40", 443)[:2] == ("Unknown", "storage")
    assert decide([tagged], "203.0.113.40", 443)[0] == "Allow"
    assert decide([tagged, rule("deny", 4000, "Deny")], "203.0.113.40", 80)[0] == "Deny"


def test_inline_rules_of_the_group_count_too():
    after = {"name": "nsg", "security_rule": [rule("deny", 100, "Deny")], "resource_group_name": "rg"}
    groups = read_groups([{"type": "azurerm_network_security_group", "address": "a",
                           "change": {"actions": ["no-op"], "after": after}}])
    assert groups["nsg"].inline
    flow = Flow("Outbound", ip_address(ME), ip_address("10.20.4.21"), 1433)
    assert groups["nsg"].decide(flow, REACH)[:2] == ("Deny", "deny")
