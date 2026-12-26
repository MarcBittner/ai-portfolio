import itertools
from datetime import date, timedelta

from denialplanner import score

TODAY = date(2026, 5, 11)
RATE = 5200  # $52.00 an hour of biller time


def claim(allowed, denial_days_ago=30, carc="CO-16", claim_id=1):
    return {"id": claim_id, "allowed_cents": allowed, "carc": carc,
            "denial_date": TODAY - timedelta(denial_days_ago)}


def code(worked, overturned, minutes, fix_class="npi"):
    return {"appeals_worked": worked, "appeals_overturned": overturned, "minutes": minutes,
            "fix_class": fix_class}


PAYER = {"appeal_window_days": 90}


def test_a_small_fast_claim_outranks_a_large_slow_one():
    """$420 at 43 of 48 overturned in 4 min beats $1,900 at 14 of 61 in 25 min."""
    small = score.score(claim(42000), PAYER, code(48, 43, 4), TODAY, RATE)
    large = score.score(claim(190000), PAYER, code(61, 14, 25, "auth"), TODAY, RATE)
    assert small["expected_cents"] == 37278
    assert small["yield_cents_per_hour"] == 559175
    assert large["expected_cents"] == 41440
    assert large["yield_cents_per_hour"] == 99456
    assert large["expected_cents"] > small["expected_cents"]
    assert small["yield_cents_per_hour"] > large["yield_cents_per_hour"]


def test_the_biller_rate_decides_whether_a_small_claim_is_worth_touching():
    cheap_fix = code(50, 29, 15, "diagnosis")
    at_52 = score.score(claim(1800), PAYER, cheap_fix, TODAY, RATE)
    at_20 = score.score(claim(1800), PAYER, cheap_fix, TODAY, 2000)
    assert at_52["expected_cents"] == -256 and at_52["bucket"] == "negative"
    assert "costs more than the claim returns" in at_52["bucket_reason"]
    assert at_20["expected_cents"] == 544 and at_20["bucket"] == "workable"


def test_buckets():
    assert score.score(claim(50000, 95), PAYER, code(48, 43, 4), TODAY, RATE)["bucket"] == "expired"
    assert score.score(claim(50000, 87), PAYER, code(48, 43, 4), TODAY, RATE)["bucket"] == "deadline"
    assert score.score(claim(50000, 30), PAYER, code(97, 0, 45), TODAY, RATE)["bucket"] == "not_workable"
    expired = score.score(claim(50000, 91), PAYER, code(48, 43, 4), TODAY, RATE)
    assert expired["days_left"] == -1 and "1 days past the appeal window" in expired["bucket_reason"]


def test_a_claim_with_no_overturn_history_is_never_called_workable():
    out = score.score(claim(900000), PAYER, code(0, 0, 10), TODAY, RATE)
    assert out["bucket"] == "not_workable" and out["overturn_rate"] == 0.0


def scored(claim_id, bucket, minutes, expected, yield_per_hour, days=40):
    return {"id": claim_id, "bucket": bucket, "minutes": minutes, "expected_cents": expected,
            "yield_cents_per_hour": yield_per_hour, "days_left": days}


PLAN_INPUT = [
    scored(1, "deadline", 25, 41440, 99456, days=3),
    scored(2, "deadline", 4, 37278, 559175, days=1),
    scored(3, "workable", 4, 30000, 450000),
    scored(4, "workable", 12, 20000, 100000),
    scored(5, "workable", 45, 50000, 66667),
    scored(6, "negative", 15, -256, -1024),
    scored(7, "expired", 4, 0, 0),
]


def test_the_plan_takes_the_closing_window_before_the_better_yield():
    one_hour = score.plan(PLAN_INPUT, 1.0)
    assert one_hour["claim_ids"] == [2, 1, 3, 4]
    assert one_hour["minutes_used"] == 45 and one_hour["minutes_idle"] == 15
    assert one_hour["expected_cents"] == 41440 + 37278 + 30000 + 20000
    assert one_hour["left_claims"] == 1 and one_hour["left_cents"] == 50000
    assert one_hour["expiring_unworked_claims"] == 0
    assert "none closing within 5 days" in one_hour["advice"]
    assert "next claim on the list needs 45 min" in one_hour["advice"]


def test_too_few_hours_name_the_claims_whose_window_closes():
    quarter = score.plan(PLAN_INPUT, 0.25)
    assert quarter["claim_ids"] == [2]
    assert quarter["expiring_unworked_claims"] == 1 and quarter["expiring_unworked_cents"] == 41440
    assert quarter["left_claims"] == 4 and quarter["left_cents"] == 141440
    assert "lose their appeal window within 5 days and do not fit" in quarter["advice"]
    assert "11 min are left over and the next claim on the list needs 25 min" in quarter["advice"]
    assert score.plan(PLAN_INPUT, 0.0)["advice"] == "These hours do not reach the first claim, which needs 4 min."


def test_more_hours_only_ever_add_claims_to_the_same_list():
    picked = [score.plan(PLAN_INPUT, h)["claim_ids"] for h in (0.0, 0.25, 0.5, 1.0, 2.0)]
    for shorter, longer in itertools.pairwise(picked):
        assert longer[:len(shorter)] == shorter
    assert picked[-1] == [2, 1, 3, 4, 5]
