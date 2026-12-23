from types import SimpleNamespace

from desk.credit import amount_financed, evaluate, monthly_payment

PROGRAM = SimpleNamespace(
    id=1, name="Prime", brand="", unit_types=["Boat"], min_score=660, max_advance_pct=100,
    max_payment_pct=40, apr="9.00", max_term=120,
)
DEAL = {"price_cents": 3_000_000, "down_cents": 600_000, "income_cents": 700_000,
        "debt_cents": 100_000, "score": 700, "term": 120, "unit_type": "Boat", "brand": "Northwake"}


def test_monthly_payment_matches_amortisation_table():
    assert monthly_payment(1_000_000, 6.0, 60) == 19_333
    assert monthly_payment(120_000, 0, 12) == 10_000


def test_approved_within_every_limit():
    offer = evaluate(PROGRAM, DEAL)
    assert offer["approved"] and offer["reasons"] == []
    assert offer["amount_cents"] == amount_financed(3_000_000, 600_000)


def test_counter_down_payment_is_enough_and_not_much_more():
    deal = {**DEAL, "down_cents": 0}
    offer = evaluate(PROGRAM, deal)
    assert not offer["approved"]
    counter = offer["counter_down_cents"]
    assert evaluate(PROGRAM, {**deal, "down_cents": counter})["approved"]
    assert not evaluate(PROGRAM, {**deal, "down_cents": counter - 10_000})["approved"]


def test_low_score_gets_no_counteroffer():
    offer = evaluate(PROGRAM, {**DEAL, "score": 600})
    assert not offer["approved"] and offer["counter_down_cents"] is None


def test_term_is_capped_by_the_program():
    assert evaluate(PROGRAM, {**DEAL, "term": 180})["term"] == 120
