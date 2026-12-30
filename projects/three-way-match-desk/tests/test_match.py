import pytest
from fastapi.testclient import TestClient

from matchdesk.app import app

client = TestClient(app)
FIXED = {"dedupe": True, "normalise": True, "tolerance_pct": 1}
HEAD = "invoice_no,vendor,po_number,line,qty,unit_price\n"


def run(**settings):
    r = client.post("/api/run", json=settings)
    assert r.status_code == 200, r.text
    return r.json()


def status(result):
    return {(x["invoice_no"], x["line"]): x["status"] for x in result["lines"]}


def test_each_line_gets_the_right_answer_once_the_data_is_clean():
    assert status(run(**FIXED)) == {
        ("HA-7781", 1): "matched",
        ("HA-7781", 2): "price_over",
        ("MI-330", 1): "billed_over_received",
        ("BF-9012", 1): "matched",
        ("CC-118", 1): "price_over",
        ("HA-7802", 1): "billed_over_received",
        ("OM-41", 1): "matched",
        ("OM-41R", 1): "billed_over_order",
        ("MI-341", 1): "billed_over_received",
        ("BF-9020", 1): "matched",
        ("OM-44", 1): "not_received",
        ("CC-131", 1): "no_po",
    }


def test_repeated_receipts_would_pay_for_goods_never_received():
    raw = run(dedupe=False, normalise=True)
    assert status(raw)[("MI-341", 1)] == "matched"
    assert raw["blocked"]


def test_nothing_is_sent_while_a_blocking_check_fails():
    for settings in ({}, {"dedupe": True}, {"normalise": True}):
        sent = client.post("/api/send", json=settings).json()
        assert sent["sent"] == [] and sent["refused"]


def test_sending_twice_pays_once():
    first = client.post("/api/send", json=FIXED).json()
    assert [x["invoice_no"] for x in first["sent"]] == ["BF-9012", "BF-9020", "OM-41"]
    keys = [x["idempotency_key"] for x in first["sent"]]
    again = client.post("/api/send", json={**FIXED, "already_sent": keys}).json()
    assert again["sent"] == [] and again["skipped"] == 3


def test_one_bad_line_holds_the_whole_invoice():
    held = {i["invoice_no"]: i["matched"] for i in run(**FIXED)["invoices"]}
    assert held["HA-7781"] is False


def test_tolerance_is_inclusive_at_the_limit():
    # HA-7781 line 2 is exactly 2 % above the order price.
    assert status(run(**{**FIXED, "tolerance_pct": 2}))[("HA-7781", 2)] == "matched"
    assert status(run(**{**FIXED, "tolerance_pct": 1.9}))[("HA-7781", 2)] == "price_over"


def test_pasted_invoices_are_matched():
    out = run(**FIXED, csv=HEAD + "X-1,Harbor Alloys,po2001,1,40,312.50\n")
    assert status(out) == {("X-1", 1): "matched"}
    out = run(**FIXED, csv=HEAD + "X-2,Cinder Cabling,PO-2001,1,1,1\n")
    assert status(out) == {("X-2", 1): "wrong_vendor"}


@pytest.mark.parametrize("body,field", [
    ("nonsense", "header"),
    (HEAD, "header"),
    (HEAD + "a,b,c,1,0,1", "qty"),
    (HEAD + "a,b,c,1,1,NaN", "unit_price"),
    (HEAD + "a,b,c,1,1,1.005", "unit_price"),
    (HEAD + "a,b,c,x,1,1", "line"),
    (HEAD + "a,b,c,1,1", "columns"),
])
def test_wrong_input_names_the_field(body, field):
    r = client.post("/api/run", json={"csv": body})
    assert r.status_code == 422 and r.json()["field"] == field


def test_page_and_health():
    assert client.get("/health").json() == {"ok": True}
    assert "Made-up data" in client.get("/").text
