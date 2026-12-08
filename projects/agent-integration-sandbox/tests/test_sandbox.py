from agent_sandbox.sandbox import Sandbox, parse_repair_orders, soap_request


def test_tenants_are_isolated(vins):
    v101, v102 = vins
    sb = Sandbox()
    assert sb.rest("101", "GET", f"/vehicles/{v101}")[0] == 200
    assert sb.rest("101", "GET", f"/vehicles/{v102}")[0] == 404
    assert sb.rest("999", "GET", "/deals")[0] == 404


def test_soap_roundtrip_and_isolation(vins):
    v101, v102 = vins
    sb = Sandbox()
    st, xml = sb.soap("101", soap_request(v101))
    rows = parse_repair_orders(xml)
    assert st == 200 and len(rows) == 2 and sum(r["total"] for r in rows) == 1329
    assert parse_repair_orders(sb.soap("101", soap_request(v102))[1]) == []
    open_only = parse_repair_orders(sb.soap("101", soap_request(v101, "open"))[1])
    assert [r["status"] for r in open_only] == ["open"]


def test_soap_rejects_entities_oversize_and_garbage():
    sb = Sandbox()
    assert sb.soap("101", '<!DOCTYPE x [<!ENTITY a "b">]><x/>')[0] == 400
    assert sb.soap("101", "x" * 5000)[0] == 413
    assert sb.soap("101", "<not xml")[0] == 400


def test_dry_run_does_not_mutate_and_write_can_roll_back():
    sb = Sandbox()
    before = sb.rest("101", "GET", "/deals", {"id": "D-1001"})[1]["deals"][0]["amount"]
    st, body = sb.rest("101", "POST", "/deals/D-1001/price-adjustment", {"dry_run": 1},
                       {"amount": 150})
    assert st == 200 and body["dry_run"]
    assert sb.rest("101", "GET", "/deals", {"id": "D-1001"})[1]["deals"][0]["amount"] == before
    st, body = sb.rest("101", "POST", "/deals/D-1001/price-adjustment", None, {"amount": 150})
    assert body["after"] == before - 150
    assert sb.rest("102", "POST", f"/undo/{body['tx']}")[0] == 404
    assert sb.rest("101", "POST", f"/undo/{body['tx']}")[0] == 200
    assert sb.rest("101", "GET", "/deals", {"id": "D-1001"})[1]["deals"][0]["amount"] == before


def test_backend_guards():
    sb = Sandbox()
    assert sb.rest("101", "POST", "/deals/D-1001/price-adjustment", {"dry_run": 1},
                   {"amount": 900})[1]["error"] == "below margin floor"
    assert sb.rest("101", "POST", "/deals/D-1001/deposit-refund", {"dry_run": 1},
                   {"amount": 2000})[1]["error"] == "refund exceeds deposit held"
    assert sb.rest("101", "POST", "/deals/D-1001/deposit-refund", {"dry_run": 1},
                   {"amount": "5"})[0] == 422
