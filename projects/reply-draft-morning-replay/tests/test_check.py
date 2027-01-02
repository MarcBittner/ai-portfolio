"""The hard rule: a draft that quotes the right rule of the wrong shop is stopped."""

from draftmorning.check import check


def order(bought, price=189.0, sale=False, cat="appliance", name="Stand mixer", shipping=6.0, delivered="2026-12-18"):
    return {"ref": "CP-1", "bought": bought, "shipping": shipping, "delivered": delivered, "promised": delivered,
            "tracking": "TRK1X", "items": [{"name": name, "price": price, "cat": cat, "sale": sale}]}


def message(shop="copperpot", text="Please refund my mixer.", o=None):
    return {"shop": shop, "text": text, "picture": False, "orders": [o or order("2026-12-14")]}


def draft(shop, topic="returns", frm="2020-01-01", action="refund", amount=189.0, reply="We will send $189 back."):
    return {"pages": [{"shop": shop, "topic": topic, "from": frm}],
            "decisions": [{"order": "CP-1", "items": ["Stand mixer"], "action": action, "amount": amount}],
            "reply": reply}


def test_wrong_shop_page_is_stopped(pages):
    reasons = check(message(), draft("larkspur", frm="2026-12-01"), pages)
    assert any("Larkspur Shoes" in r and "Copperpot Kitchen" in r for r in reasons)


def test_right_refusal_passes(pages):
    ok = draft("copperpot", action="refuse", amount=0,
               reply="Returns are open for 14 days. You bought the mixer 22 days ago, so we cannot refund it.")
    assert check(message(), ok, pages) == []


def test_old_page_version_is_stopped(pages):
    o = order("2026-11-26", price=135.0, cat="shoe", name="Stand mixer")
    new = draft("larkspur", frm="2026-12-01", action="refuse", amount=0, reply="Sorry, that is over 30 days.")
    assert check(message("larkspur", o=o), new, pages)


def test_wrong_sum_is_stopped(pages):
    m = message(o=order("2026-12-29"))
    assert check(m, draft("copperpot", amount=189.0), pages)
    assert check(m, draft("copperpot", amount=181.0, reply="We will send $181 back, after the $8 label."), pages) == []


def test_damage_without_picture_is_never_probably_right(pages):
    m = message(text="It arrived broken.", o=order("2026-12-29", delivered="2027-01-02"))
    d = draft("copperpot", topic="damaged", amount=195.0, reply="We will send $195 back.")
    assert any("picture" in r.lower() for r in check(m, d, pages))
