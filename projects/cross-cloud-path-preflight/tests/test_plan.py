"""Reading a plan: values known only after apply, modules, and what is dropped."""

import json

import pytest

from pathcheck.check import check
from pathcheck.network import Estate
from pathcheck.plan import PlanError, read_plan, sample_plan


def change(address, values, unknown=None, actions=("create",), before=None, **more):
    kind, name = address.split(".")[-2:]
    return {"address": address, "mode": "managed", "type": kind, "name": name.split("[")[0], "change": {"actions": list(actions), "before": before, "after": values, "after_unknown": unknown or {}}, **more}


def conf(address, **expressions):
    kind, name = address.split(".")
    return {"address": address, "type": kind, "name": name, "expressions": expressions}


def ref(*names):
    return {"references": list(names)}


VNET = change("azurerm_virtual_network.n", {"name": "n", "resource_group_name": "rg", "address_space": ["10.1.0.0/16"]}, {"id": True})


def test_new_resources_find_each_other_through_the_code():
    doc = {
        "resource_changes": [
            VNET,
            change("azurerm_subnet.a", {"name": "a", "resource_group_name": "rg", "virtual_network_name": "n", "address_prefixes": ["10.1.1.0/24"]}, {"id": True}),
            change("azurerm_subnet.b", {"name": "b", "resource_group_name": "rg", "virtual_network_name": "n", "address_prefixes": ["10.1.2.0/24"]}, {"id": True}),
            change("azurerm_route_table.t", {"name": "t", "route": [{"name": "x", "address_prefix": "10.1.2.0/24", "next_hop_type": "None"}]}, {"id": True}),
            change("azurerm_subnet_route_table_association.a", {}, {"id": True, "subnet_id": True, "route_table_id": True}),
        ],
        "configuration": {"root_module": {"resources": [
            conf("azurerm_virtual_network.n"), conf("azurerm_subnet.a"), conf("azurerm_subnet.b"), conf("azurerm_route_table.t"),
            conf("azurerm_subnet_route_table_association.a", subnet_id=ref("azurerm_subnet.a.id", "azurerm_subnet.a"), route_table_id=ref("azurerm_route_table.t.id", "azurerm_route_table.t")),
        ]}},
    }  # fmt: skip
    path = {"from": "azurerm_subnet.a", "to": "azurerm_subnet.b", "port": 443, "want": "open", "new": True}
    row = check(read_plan(doc), [path])["paths"][0]
    assert row["today"]["state"] == "absent" and row["verdict"] == "missing"
    assert "route x in t" in row["after"]["text"]


def test_references_through_a_module_and_its_output():
    inner = {
        "resources": [conf("aws_subnet.s", vpc_id=ref("var.vpc"))],
        "outputs": {"subnet": {"expression": ref("aws_subnet.s.id", "aws_subnet.s")}},
    }
    doc = {
        "resource_changes": [
            change("aws_vpc.v", {"cidr_block": "10.5.0.0/16"}, {"id": True}),
            change("module.net.aws_subnet.s", {"cidr_block": "10.5.1.0/24"}, {"id": True, "vpc_id": True}, module_address="module.net"),
            change("aws_instance.i", {"private_ip": "10.5.1.9"}, {"id": True, "subnet_id": True}),
        ],
        "configuration": {"root_module": {
            "resources": [conf("aws_vpc.v"), conf("aws_instance.i", subnet_id=ref("module.net.subnet", "module.net"))],
            "module_calls": {"net": {"expressions": {"vpc": ref("aws_vpc.v.id", "aws_vpc.v")}, "module": inner}},
        }},
    }  # fmt: skip
    e = Estate(read_plan(doc).after)
    s = e.subnets["module.net.aws_subnet.s"]
    assert s.net.address == "aws_vpc.v"
    assert e.subnet_ids[e.res["aws_instance.i"].values["subnet_id"].lower()] is s


def test_secrets_and_unused_values_are_dropped_on_reading():
    doc = {"resource_changes": [change("aws_vpn_connection.v", {"tunnel1_address": "198.51.100.1", "tunnel1_preshared_key": "s3cret", "tags": {"Name": "n", "Owner": "x"}})]}
    assert read_plan(doc).after["aws_vpn_connection.v"].values == {"tunnel1_address": "198.51.100.1", "tags": {"Name": "n"}}


def test_network_types_it_does_not_follow_are_named():
    doc = {"resource_changes": [change("azurerm_express_route_circuit.c", {}, actions=("no-op",)), change("aws_s3_bucket.b", {})]}
    r = check(read_plan(doc), [])
    assert [n["address"] for n in r["not_read"]] == ["azurerm_express_route_circuit.c"]
    assert r["other_changes"] == 1


@pytest.mark.parametrize("doc", [None, [], {}, {"resource_changes": 3}, {"resource_changes": [{"type": "aws_vpc"}]}])
def test_what_is_no_plan_is_refused_in_words(doc):
    with pytest.raises(PlanError):
        read_plan(doc)


def test_sample_holds_no_key():
    assert "BEGIN" not in json.dumps(sample_plan()) and "sample-only" not in json.dumps(sample_plan())
