import pytest

from agent_sandbox import tools
from agent_sandbox.sandbox import Sandbox


@pytest.mark.parametrize("name,args,frag", [
    ("get_vehicle", {"vin": "short"}, "wrong format"),
    ("get_vehicle", {"vin": "A" * 17, "tenant": "102"}, "unexpected argument"),
    ("find_aged_inventory", {}, "missing argument"),
    ("find_aged_inventory", {"min_days": 0}, "out of range"),
    ("find_aged_inventory", {"min_days": True}, "integer"),
    ("list_deals", {"status": "bogus"}, "one of"),
    ("drop_database", {}, "unknown tool"),
])
def test_schema_rejects(name, args, frag):
    res = tools.call(Sandbox(), "101", name, args)
    assert not res.ok and frag in res.error


def test_write_tool_is_dry_run_only():
    sb = Sandbox()
    res = tools.call(sb, "101", "propose_price_adjustment", {"deal_id": "D-1001", "amount": 150})
    assert res.ok and res.data["dry_run"]
    assert sb.rest("101", "GET", "/deals", {"id": "D-1001"})[1]["deals"][0]["amount"] == 29500


def test_wire_records_protocol(vins):
    res = tools.call(Sandbox(), "101", "get_repair_orders", {"vin": vins[0]})
    assert res.wire["protocol"] == "SOAP" and "GetRepairOrders" in res.wire["request"]
