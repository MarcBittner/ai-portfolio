import pytest

from msp_offer import adoption, evaluate, offer, pricing, review, roadmap, runbook
from msp_offer.samples import SAMPLES

P = {"front_tb": 40, "workloads": 120}


def test_eval_all_pass():
    out = evaluate.run()
    assert [r for r in out["rows"] if not r["pass"]] == []


@pytest.mark.parametrize("sid,tier", [("bronze", "Bronze"), ("silver", "Silver"), ("gold", "Gold"), ("gap", None), ("inject", "Bronze")])
def test_samples_classified(sid, tier):
    s = next(x for x in SAMPLES if x["id"] == sid)
    assert offer.build(s["text"], P)["classification"]["tier"] == tier


def test_gap_lists_what_is_missing():
    s = next(x for x in SAMPLES if x["id"] == "gap")
    o = offer.build(s["text"], P)
    assert not o["sellable"]
    assert any("retention" in g for g in o["classification"]["gaps_to_next"])
    assert any("restore testing" in g for g in o["classification"]["gaps_to_next"])


def test_parse_values():
    c = runbook.parse("Backups run every 4 hours. Restore within 8 hours. Retained for 1 year, immutable. "
                      "Restore tests run quarterly.")
    assert (c["rpo_h"], c["rto_h"], c["retention_d"], c["immutable"], c["restore_test_days"]) == (4, 8, 365, True, 90)


def test_negated_immutable():
    assert runbook.parse("Snapshots are not immutable.")["immutable"] is False


def test_pricing_monotonic_and_margin():
    ladder = [pricing.price(t, 40, 120) for t in ("Bronze", "Silver", "Gold")]
    prices = [x["monthly_price"] for x in ladder]
    assert prices == sorted(prices)
    for x in ladder:
        assert x["monthly_price"] > x["monthly_cost"]
        assert abs(1 - x["monthly_cost"] / x["monthly_price"] - x["margin_pct"] / 100) < 0.01


def test_sovereign_costs_more():
    assert pricing.price("Silver", 40, 120, sovereign=True)["monthly_price"] > pricing.price("Silver", 40, 120)["monthly_price"]


def test_sizing_formula():
    assert pricing.size(10, 2, 30, 2.0)["stored_tb"] == 8.0


def test_compliance_gdpr_needs_sovereign():
    s = next(x for x in SAMPLES if x["id"] == "silver")
    o = offer.build(s["text"], {**P, "frameworks": ["GDPR", "HIPAA"]})
    by = {c["framework"]: c for c in o["compliance"]}
    assert not by["GDPR"]["supported"] and "sovereign_region" in by["GDPR"]["missing"]
    assert by["HIPAA"]["supported"]


def test_gate_blocks_absolute_and_unknown_numbers():
    o = offer.build(SAMPLES[1]["text"], P)
    ok = offer.allowed_numbers(o)
    assert review.check("Backups every 4 hours, kept 90 days.", ok)["passed"]
    assert not review.check("We guarantee recovery.", ok)["passed"]
    assert not review.check("Restore in 3 hours.", ok)["passed"]


def test_roadmap_matches_gaps_only():
    r = roadmap.recommend("northwind")
    ids = {x["id"] for x in r["recommendations"]}
    assert ids == {"R3", "R4", "R5"}
    assert roadmap.recommend("nobody") is None


def test_adoption_numbers():
    s = adoption.summary()
    assert s["workshops"] == 8 and s["launched"] == 5 and s["conversion_pct"] == 62.5
    assert s["avg_days_to_launch"] == 70.8
    assert any("Partner F" in f for f in s["follow_ups"])
