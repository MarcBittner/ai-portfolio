from datetime import date

from prodesk import ai, rules, stripe_sim


def test_price_moves_with_the_day_and_the_client():
    assert rules.price(10_000, date(2026, 1, 3), 0, 0) == (11_000, ["Weekend +10%"])
    assert rules.price(10_000, date(2026, 1, 6), 0, 3)[0] == 8_000
    assert rules.price(10_000, date(2026, 1, 6), 240, 0) == (10_000, [])


def test_card_risk_approves_reviews_and_blocks():
    base = {"paid_before": 5, "total": 6000, "typical": 6000, "tip": 0, "declines_today": 0}
    assert rules.risk(card_zip_matches=True, new_card=False, **base)[1] == "approve"
    assert rules.risk(card_zip_matches=False, new_card=True, **base)[1] == "review"
    score, decision, reasons = rules.risk(card_zip_matches=False, new_card=True, **base | {"declines_today": 3})
    assert (score, decision, len(reasons)) == (85, "block", 2)


def test_underwriting_declines_on_disputes_and_halves_on_a_slowdown():
    good = {"months": 6, "last30": 300_000, "prior60": 600_000, "payments": 200, "disputes": 1}
    assert rules.underwrite(**good)["offer"] == 180_000
    assert rules.underwrite(**good | {"disputes": 5})["offer"] == 0
    assert rules.underwrite(**good | {"last30": 150_000})["offer"] == 75_000


def test_webhook_signature_rejects_tampering_and_old_stamps():
    header = stripe_sim.sign('{"a":1}')
    assert stripe_sim.verify('{"a":1}', header)
    assert not stripe_sim.verify('{"a":2}', header)
    assert not stripe_sim.verify('{"a":1}', stripe_sim.sign('{"a":1}', 1))


def test_a_rewrite_that_changes_a_fact_is_thrown_away():
    draft = "A nail trim is $25. I have Fri Jan 9 at 9:00 am."
    assert ai.reword(draft, lambda d: "Nail trims are $25! How about Fri Jan 9 at 9:00 am?")["text"].startswith("Nail")
    for bad in ["Nail trims are $20. Fri Jan 9 at 9:00 am?", "Nail trims are $25. Friday at 9:30?"]:
        assert ai.reword(draft, lambda d, bad=bad: bad)["text"] == draft
