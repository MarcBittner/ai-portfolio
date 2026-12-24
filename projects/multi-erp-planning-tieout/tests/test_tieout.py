import pytest
from helpers import cells, im, ix, run, sap, world

from tieout import pipeline
from tieout.gate import verdict
from tieout.models import LeaveOut, MapCustomer, MapItem, SetPack, State


def row(doc, item="S-A", qty="10.000", unit="KAR", amt="120.00", cust="9001", kind="M", day="20260701", cur="USD"):
    return f"{doc}|000010|{kind}|{day}|{cust}|{item}|{qty}|{unit}|{amt}|{cur}"


def test_cases_become_eaches_and_credits_turn_negative():
    # 10 cases x 12 = 120 each; the file prints credits without a sign, billing type O carries it.
    text = sap(row(1), row(2, qty="2.000", amt="24.00", kind="O"))
    r = run({"sap": (text, 2, 8, 9600)})
    assert sum(g["units"] for g in r.gold) == 96
    assert r.tieout[0]["diff_qty"] == 0 and r.tieout[0]["diff_amount"] == 0


def test_converting_line_by_line_leaves_cents_that_are_named():
    # 0.73 x 0.35 = 0.2555 -> 0.26 three times = 0.78; the total 1.05 converts to 0.7665 -> 0.77.
    text = sap(*[row(i, qty="1.000", unit="ST", amt="0.35", cur="CAD") for i in (1, 2, 3)])
    w = world()
    w["products"][0]["price_cents"] = 26
    r = run({"sap": (text, 3, 3, 105)}, masters=w)
    assert r.tieout[0]["gold_usd"] == 78
    assert r.tieout[0]["fx_rounding"] == 1
    assert r.tieout[0]["diff_amount"] == 0


def test_a_wrong_pack_size_ties_but_is_caught_by_the_price():
    # Master says 24 a case, the money says 12: $12.00 / 24 = $0.50 against a $1.00 list price.
    w = world()
    w["item_master"][0]["eaches"] = 24
    files = {"sap": (sap(row(1)), 1, 10, 12000)}
    r = run(files, masters=w)
    assert r.tieout[0]["diff_amount"] == 0
    e = r.exceptions[0]
    assert (e["kind"], e["item"], e["suggest"]) == ("pack", "S-A", 12)
    assert not verdict(r, 100.0)["ready"]
    fixed = run(files, State(decisions=[SetPack(source="sap", item="S-A", unit="KAR", eaches=12)]), w)
    assert sum(g["units"] for g in fixed.gold) == 120 and verdict(fixed, 0)["ready"]
    kept = run(files, State(decisions=[SetPack(source="sap", item="S-A", unit="KAR", eaches=24, confirmed=True)]), w)
    assert sum(g["units"] for g in kept.gold) == 240


def test_a_reused_item_number_follows_the_ship_date():
    w = world()
    w["item_crosswalk"] = [ix("sap", "S-A", "A", to="2026-07-12"), ix("sap", "S-A", "C", frm="2026-07-13")]
    w["products"][2]["price_cents"] = 110
    r = run({"sap": (sap(row(1, day="20260712"), row(2, day="20260713")), 2, 20, 24000)}, masters=w)
    assert len(cells(r, sku="A")) == 1 and len(cells(r, sku="C")) == 1


def test_overlapping_mappings_are_refused_before_they_double_a_shipment():
    d = [MapItem(source="sap", item="S-A", sku="B")]
    with pytest.raises(pipeline.RuleError, match="already"):
        run({"sap": (sap(row(1)), 1, 10, 12000)}, State(decisions=d))


def test_if_a_join_doubles_a_line_the_tie_out_shows_it(monkeypatch):
    monkeypatch.setattr(pipeline, "check_crosswalk", lambda rows: None)
    w = world()
    w["item_crosswalk"].append(ix("sap", "S-A", "A"))
    r = run({"sap": (sap(row(1)), 1, 10, 12000)}, masters=w)
    assert r.tieout[0]["diff_qty"] == 10 and r.tieout[0]["diff_amount"] == 12000
    assert not verdict(r, 100.0)["ready"]


def test_unmapped_item_then_mapped_then_customer():
    w = world()
    w["item_master"].append(im("sap", "S-N", "KAR", 12, descr="Alpha soap 1L", gtin="1"))
    files = {"sap": (sap(row(1, item="S-N", cust="9999")), 1, 10, 12000)}
    r = run(files, masters=w)
    assert r.exceptions[0]["kind"] == "item" and r.exceptions[0]["candidates"][0]["sku"] == "A"
    s = State(decisions=[MapItem(source="sap", item="S-N", sku="A")])
    r = run(files, s, w)
    assert r.exceptions[0]["kind"] == "customer" and r.gold == []
    s.decisions.append(MapCustomer(source="sap", customer="9999", key="C2"))
    r = run(files, s, w)
    assert r.exceptions == [] and cells(r, customer="C2")[0]["units"] == 120


def test_left_out_lines_stay_on_the_tie_out():
    files = {"sap": (sap(row(1), row(2, item="FREIGHT", qty="1.000", amt="5.00")), 2, 11, 12500)}
    s = State(decisions=[LeaveOut(source="sap", item="FREIGHT", reason="Freight, not product")])
    r = run(files, s)
    t = r.tieout[0]
    assert (t["left_amount"], t["held_amount"], t["diff_amount"]) == (500, 0, 0)


def test_small_named_gaps_may_go_out_large_ones_may_not():
    w = world()
    files = {
        "sap": (sap(row(1, qty="99.000", amt="1188.00"), row(2, item="NEW", qty="1.000", amt="12.00")), 2, 100, 120000)
    }
    r = run(files, masters=w)
    assert verdict(r, 1.0)["ready"] and verdict(r, 1.0)["held_pct"] == 1.0
    assert not verdict(r, 0.9)["ready"]


def test_a_held_credit_does_not_cancel_a_held_sale():
    # $120 sold and $120 credited, both on an unknown item: net zero, yet everything is held.
    text = sap(row(1, item="NEW"), row(2, item="NEW", kind="O"))
    v = verdict(run({"sap": (text, 2, 0, 0)}), 1.0)
    assert v["held_usd"] == 0 and v["held_pct"] == 100.0 and not v["ready"]
