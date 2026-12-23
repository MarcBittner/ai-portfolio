from datetime import date

from loandesk import rules
from loandesk.management.commands.seed import NURSING

FACTS = {"state": "MA", "enrollment": "half_time_or_more", "cost_of_attendance": 3_800_000, "other_aid": 1_400_000,
         "requested": 1_800_000, "credit_score": 712, "cosigner_score": None, "debt_to_income": 28}


def test_clean_application_is_approved_for_the_amount_asked():
    result = rules.decide(FACTS, NURSING)
    assert (result["outcome"], result["amount"], result["reasons"]) == ("approved", 1_800_000, [])


def test_amount_is_capped_at_cost_less_other_aid():
    result = rules.decide({**FACTS, "other_aid": 2_600_000}, NURSING)
    assert (result["outcome"], result["amount"]) == ("approved", 1_200_000)


def test_declines_carry_specific_reasons_and_never_more_than_four():
    bad = {**FACTS, "state": "NJ", "enrollment": "less_than_half_time", "credit_score": 500, "debt_to_income": 90,
           "other_aid": 4_000_000}
    result = rules.decide(bad, NURSING)
    assert result["outcome"] == "declined" and result["amount"] == 0
    assert len(result["reasons"]) == 4 and all(result["reasons"])


def test_protected_characteristics_do_not_change_a_decision():
    assert rules.decide({**FACTS, "age": 61, "sex": "f", "marital_status": "single"}, NURSING) == \
        rules.decide(FACTS, NURSING)


def test_score_just_above_the_floor_goes_to_a_person():
    assert rules.decide({**FACTS, "credit_score": 668}, NURSING)["outcome"] == "review"


def test_apr_exceeds_the_rate_when_there_is_a_fee_and_matches_it_without():
    assert rules.disclosure(1_800_000, {**NURSING, "deferral_months": 0})["apr"] > 8.25
    plain = rules.disclosure(1_800_000, {**NURSING, "deferral_months": 0, "fee_bps": 0})
    assert abs(plain["apr"] - 8.25) < 0.01


def test_finance_charge_is_payments_less_amount_financed():
    d = rules.disclosure(1_800_000, NURSING)
    assert d["finance_charge"] == d["total_of_payments"] - d["amount_financed"]
    assert d["amount_financed"] == 1_800_000 - 54_000


def test_business_days_skip_weekends_and_holidays():
    assert rules.add_business_days(date(2026, 12, 24), 2) == date(2026, 12, 29)


def test_replay_pays_interest_first_and_ages_the_oldest_unpaid_installment():
    pay = {"kind": "payment", "on": date(2026, 9, 5), "amount_cents": 20_000, "reference": "A"}
    s = rules.replay(1_000_000, 1200, 20_000, date(2026, 9, 5), [pay], date(2026, 12, 1))
    assert s["lines"][0]["to_interest"] == 10_000 and s["lines"][0]["to_principal"] == 10_000
    assert s["days_past_due"] == 57 and s["bucket"] == "30-59" and s["past_due"] == 40_000


def test_forbearance_clears_past_due():
    entry = {"kind": "forbearance", "on": date(2026, 12, 1), "amount_cents": 0, "reference": None}
    s = rules.replay(1_000_000, 1200, 20_000, date(2026, 9, 5), [entry], date(2026, 12, 1))
    assert s["past_due"] == 0 and s["bucket"] == "current" and s["interest"] == 30_000


def test_deferment_interest_is_capitalized_only_when_repayment_starts():
    args = (1_000_000, 1200, 20_000, date(2027, 1, 5), [])
    assert rules.replay(*args, date(2026, 12, 1), 150_000)["principal"] == 1_000_000
    assert rules.replay(*args, date(2027, 1, 5), 150_000)["principal"] == 1_150_000
