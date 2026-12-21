import pytest

from flowconsole.catalog import FLOWS, SAMPLES
from flowconsole.engine import Console, MappingError, apply_mapping, get_path, parse_xml_ack


def payload(key):
    return SAMPLES[key]["payload"]


def run(c, key):
    return c.run(SAMPLES[key]["flow"], payload(key))


def test_clean_order_maps_every_field():
    r = run(Console(), "shop-ok")
    assert r.status == "ok"
    assert r.output["ExternalRef"] == "#1042"
    assert r.output["CustomerName"] == "Mara Linden"
    assert r.output["ShipCountry"] == "USA"
    assert r.output["TotalCents"] == 4998
    assert r.output["OrderDate"] == "2026-12-14"
    assert [ln["ItemCode"] for ln in r.output["lines"]] == ["ITM-1001", "ITM-2007"]


def test_unknown_sku_fails_with_lookup_fix_then_retry_succeeds():
    c = Console()
    r = run(c, "shop-unknown-sku")
    assert r.status == "failed"
    assert r.error["field"] == "lines[0].ItemCode"
    assert r.error["fix"] == {"table": "sku_to_item", "key": "TB-GOLD-LTD"}
    assert c.health()["shop-order-to-erp"]["alert"] is True
    c.set_lookup("sku_to_item", "TB-GOLD-LTD", "ITM-3001")
    again = c.retry(r.id)
    assert again.status == "ok" and again.output["lines"][0]["ItemCode"] == "ITM-3001"
    assert c.health()["shop-order-to-erp"]["alert"] is False


def test_rerun_of_processed_order_is_duplicate_and_writes_nothing():
    c = Console()
    run(c, "shop-ok")
    assert run(c, "shop-ok").status == "duplicate"


def test_missing_required_field_has_no_lookup_fix():
    r = run(Console(), "shop-no-email")
    assert r.status == "failed" and r.error["field"] == "CustomerEmail" and r.error["fix"] is None


def test_3pl_soap_envelope_and_escape():
    c = Console()
    p = dict(payload("erp-ok"), CustomerName="Mara <&> Linden")
    r = c.run("erp-order-to-3pl", p)
    assert r.status == "ok"
    ack = parse_xml_ack(r.wire)
    assert ack["Warehouse"] == "WH-EAST" and ack["Recipient"] == "Mara <&> Linden" and ack["Sku"] == "ITM-1001"


def test_unmapped_destination_fails_on_warehouse_lookup():
    r = run(Console(), "erp-unmapped-country")
    assert r.status == "failed" and r.error["fix"]["table"] == "country_to_warehouse"


def test_sftp_csv_maps_and_bad_date_fails():
    c = Console()
    ok = run(c, "sftp-ok")
    assert ok.output == [{"order_name": "#1042", "tracking_number": "1Z999AA10123456784", "tracking_company": "UPS", "shipped_on": "2026-12-15"}]
    bad = run(c, "sftp-bad-date")
    assert bad.status == "failed" and "date_iso" in bad.error["message"]


def test_switched_off_flow_skips():
    c = Console()
    c.flow_on["shop-order-to-erp"] = False
    assert run(c, "shop-ok").status == "skipped"


def test_default_and_join_rules():
    assert apply_mapping({"target": "C", "source": "x", "default": "USD"}, {}, {}) == "USD"
    with pytest.raises(MappingError):
        apply_mapping({"target": "N", "join": ["a", "b"]}, {"a": "x"}, {})
    assert get_path({"a": [{"b": 1}]}, "a.0.b") == 1


def test_every_sample_names_a_flow():
    assert all(s["flow"] in FLOWS for s in SAMPLES.values())
