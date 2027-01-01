import pytest

from stepbench import model, readers

RULE = {"kind": "item", "customer": "C-1001", "written": "BV-15", "enter": "IV-15"}


def mail(body, sender="mia.kessel@kessel.example", received="2026-11-09"):
    return {"id": "x", "received": received, "from": sender, "subject": "Order", "body": body}


@pytest.mark.parametrize("sender,answer", [
    ("Jo.Tait@brightwater.example", "C-1001"), ("new.person@kessel.example", "C-1002"),
    ("new.person@oakham.example", None),  # two branches share the domain
    ("drew30@postbox.example", None), ("who@nowhere.example", None), ("", None)])
def test_customer(sender, answer):
    assert readers.customer(mail("x", sender))[0] == answer


@pytest.mark.parametrize("body,answer", [
    ("PO: 8251/7", "8251/7"), ("P.O. no. b4068", "B4068"), ("Order number 9336.", "9336"),
    ("our ref 7200", None), ("PO 8796/2 (replaces PO 8532)", None), ("po box 12, purchase order K99", None)])
def test_po(body, answer):
    got = readers.po(mail(body))[0]
    assert got == answer if "box" not in body else got in (None, "K99")


@pytest.mark.parametrize("body,items,pieces", [
    ("2 boxes of CE-22 and 40 pcs CT15", ["CE-22", "CT-15"], [50, 40]),
    ("- 20 x 15mm copper tee", None, [20]),
    ("3 packs of 10 CE-15", ["CE-15"], None),
    ("half a box BV-22", ["BV-22"], None),
    ("FW-12 1/2 inch fibre washer, 200", ["FW-12"], None),
    ("Hello there", None, None)])
def test_items_and_quantities(body, items, pieces):
    got = readers.read(mail(body), [])
    assert got["item"][0] == items
    assert got["quantity"][0] == pieces


@pytest.mark.parametrize("body,answer", [
    ("by 03/12", "2026-12-03"), ("by 20/11/2026", "2026-11-20"), ("by 2 January", "2027-01-02"),
    ("by 11/24", None), ("by 30/02", None), ("by Thursday of next week", None), ("tomorrow", None),
    ("by 12/11 or 13/11", None), ("1/2 inch washers", "none"), ("next van is fine", "none"), ("by 01/06", None)])
def test_dates(body, answer):
    assert readers.delivery(mail(body), "C-1002", [])[0] == answer


def test_month_first_is_for_that_customer_only():
    rule = [{"kind": "date", "customer": "C-1013", "enter": "month_first"}]
    assert readers.delivery(mail("by 12/3"), "C-1013", rule)[0] == "2026-12-03"
    assert readers.delivery(mail("by 03/12"), "C-1002", rule)[0] == "2026-12-03"


def test_ask_rule_only_stops_dates_that_read_both_ways():
    rule = [{"kind": "date", "customer": None, "enter": "ask"}]
    assert readers.delivery(mail("by 11/12"), None, rule)[0] is None  # 11 December or 12 November
    assert readers.delivery(mail("by 10/12"), None, rule)[0] == "2026-12-10"  # 12 October is past


def test_own_rule_beats_the_rule_for_everybody():
    rules = [RULE | {"customer": None, "enter": "ask"}, RULE]
    assert readers.item(mail("4 x BV-15"), "C-1001", rules)[0] == ["IV-15"]
    assert readers.item(mail("4 x BV-15"), "C-1002", rules)[0] is None


def reply(**over):
    return {"customer": {"value": "C-1002", "quote": "Kessel"}, "po": {"value": "7001", "quote": "PO 7001"},
            "lines": [{"code": "CE-15", "count": 3, "unit": "box", "quote": "3 boxes of 15 mm copper elbow"}],
            "date": {"value": "2026-11-20", "quote": "20/11"}} | over


BODY = "PO 7001\n3 boxes of 15 mm copper elbow\nby 20/11\nKessel Bathrooms"


def test_model_reply_that_passes():
    got = model.check(reply(), mail(BODY), None)
    assert {k: v[0] for k, v in got.items()} == {
        "customer": "C-1002", "po": "7001", "item": ["CE-15"], "quantity": [75], "date": "2026-11-20"}


@pytest.mark.parametrize("step,over", [
    ("customer", {"customer": {"value": "C-9999", "quote": "Kessel"}}),
    ("customer", {"customer": {"value": "C-1001", "quote": "Brightwater"}}),
    ("po", {"po": {"value": "700", "quote": "PO 7001"}}),
    ("item", {"lines": [{"code": "XX-15", "count": 3, "unit": "box", "quote": "3 boxes"}]}),
    ("item", {"lines": [{"code": "CE-15", "count": 3, "unit": "box", "quote": "30 elbows"}]}),
    ("quantity", {"lines": [{"code": "CE-15", "count": -3, "unit": "each", "quote": "3 boxes"}]}),
    ("quantity", {"lines": [{"code": "CE-15", "count": "3", "unit": "each", "quote": "3 boxes"}]}),
    ("date", {"date": {"value": "2026-11-01", "quote": "20/11"}}),
    ("date", {"date": {"value": "soon", "quote": "20/11"}}),
    ("date", {"date": {"value": "2026-11-20", "quote": "20 November"}})])
def test_model_reply_that_fails_a_check_goes_to_the_clerk(step, over):
    assert model.check(reply(**over), mail(BODY), None)[step][0] is None


@pytest.mark.parametrize("raw", [None, [], {}, {"lines": "x", "po": 3, "customer": [], "date": {"value": []}}])
def test_nonsense_reply_never_raises(raw):
    assert all(v is None for v, _ in model.check(raw, mail(BODY), None).values())
