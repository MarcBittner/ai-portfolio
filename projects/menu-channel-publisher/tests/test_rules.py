from menupub import ai, rules

ITEM = {"id": 1, "name": "Waffle Fries", "price_cents": 395, "available": True}


def test_markup_rounds_half_up():
    assert rules.channel_price(1050, 15) == 1208
    assert rules.channel_price(395, 15) == 454


def test_short_name_changes_the_fingerprint():
    ch = {"markup_pct": 0}
    assert rules.fingerprint(rules.desired([ITEM], ch, {})) != rules.fingerprint(rules.desired([ITEM], ch, {1: "Fries"}))


def test_order_checks_stock_before_price():
    out = {1: {**ITEM, "available": False}}
    assert rules.check_order([{"item_id": 1, "paid_cents": 1}], out, 0)[0] == "SOLD_OUT"
    assert rules.check_order([{"item_id": 1, "paid_cents": 1}], {1: ITEM}, 0)[0] == "PRICE_MISMATCH"
    assert rules.check_order([{"item_id": 1, "paid_cents": 395}], {1: ITEM}, 0) is None


def test_a_model_note_that_drops_the_order_id_is_replaced():
    facts = {"order": "DM-1", "channel": "Kiosk", "item": "Waffle Fries", "code": "SOLD_OUT", "error": "sold out"}
    r = ai.explain(facts, chat=lambda *a: ("Something went wrong.", "m"))
    assert r["source"] == "Standard note (no model)" and "DM-1" in r["text"]
    r = ai.explain(facts, chat=lambda *a: ("DM-1 on Kiosk: Waffle Fries sold out.", "m"))
    assert r["source"] == "m"
