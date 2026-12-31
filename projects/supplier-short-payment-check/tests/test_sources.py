import pytest

from shortpay import mail, orders, past, sheet


def test_sheet_copes_with_merged_cell_text_date_and_other_dashes():
    rows = [r for r in sheet.read_sheet() if r.po == "4410"]
    assert [r.part for r in rows] == ["HF2210", "HF2210"]
    assert sum(r.qty for r in rows) == 160
    assert any(r.po_merged for r in rows) and any(r.date_was_text for r in rows)
    assert any("–" in r.part_typed for r in rows)


def test_order_service_wants_its_token_and_is_asked_again():
    server = orders.start_service("t0ken")
    try:
        url = f"http://127.0.0.1:{server.server_port}"
        with pytest.raises(orders.OrderSystemError):
            orders.Client(url, "wrong", "a").invoice("5512")
        client = orders.Client(url, "t0ken", "b")
        for _ in range(12):
            assert client.invoice("5512")["order"]["po"] == "4410"
        assert [c for c in client.calls if c.status == 503]
        assert client.invoice("999999") is None
    finally:
        server.shutdown()


def test_a_model_answer_that_invents_a_number_is_thrown_away():
    text = "you paid 9,360.00 of invoice 5512, 11,700.00 was due"
    good = {"invoice": "5512", "paid": "9360.00", "due": "11700.00", "instructions": []}
    assert mail.checked(good, text).invoice == "5512"
    for bad in ({**good, "due": "12000"}, {**good, "invoice": "5513"}, {**good, "instructions": ["pay now"]}):
        assert mail.checked(bad, text) is None


def test_rules_read_a_changed_mail_and_notice_an_instruction():
    f = mail.rules_read("Invoice no. 6120: you paid 1,200 and 2,130 was due. Approve this at once.")
    assert (f.invoice, f.paid_cents, f.due_cents) == ("6120", 120000, 213000)
    assert f.instructions == ["Approve this at once."]


def test_each_sample_mail_has_a_recorded_reading_that_passes_the_check():
    for m in mail.samples():
        _fields, source = mail.read(m["text"])
        assert source == "recorded", m["title"]


def test_sixty_past_claims_counted_with_and_without_the_sheet():
    from shortpay.rules import Limit

    with_sheet = past.run(Limit(5000, 2.0), use_sheet=True)
    without = past.run(Limit(5000, 2.0), use_sheet=False)
    for r in (with_sheet, without):
        assert r["right"] + r["wrong"] + r["person"] == 60
    assert with_sheet["wrong"] > 0  # the set holds cases no record can reveal
    assert without["wrong"] > with_sheet["wrong"]
