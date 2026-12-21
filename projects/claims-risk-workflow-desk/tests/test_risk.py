from claimsdesk import privacy
from claimsdesk.data import SEED_CLAIMS
from claimsdesk.risk import band_for, score_claim, structured_drivers


def test_band_thresholds():
    assert band_for(0) == "low"
    assert band_for(39) == "low"
    assert band_for(40) == "elevated"
    assert band_for(64) == "elevated"
    assert band_for(65) == "high"
    assert band_for(100) == "high"


def test_high_cost_claim_scores_high():
    claim = SEED_CLAIMS[0]
    risk = score_claim(claim)
    assert risk["band"] == "high"
    assert risk["action"] == "nurse_call_24h"
    assert 65 <= risk["score"] <= 100
    codes = [d["code"] for d in risk["drivers"]]
    assert "projected_cost" in codes
    assert "injury_class" in codes


def test_low_cost_claim_scores_low():
    claim = SEED_CLAIMS[4]
    risk = score_claim(claim)
    assert risk["band"] == "low"
    assert risk["action"] == "routine"


def test_signal_points_change_score_and_are_capped():
    claim = SEED_CLAIMS[1]
    base = score_claim(claim)
    with_surgery = score_claim(claim, [{"code": "surgery_planned", "quote": "surgery is planned", "source": "ai"}])
    assert with_surgery["score"] == base["score"] + 15
    assert any(d["source"] == "ai" and d["points"] == 15 for d in with_surgery["drivers"])
    capped = score_claim(claim, [{"code": "surgery_planned", "quote": "x" * 20, "source": "ai"}] * 8)
    assert capped["score"] <= 100


def test_protective_signal_lowers_score():
    claim = SEED_CLAIMS[5]
    base = score_claim(claim)
    lowered = score_claim(claim, [{"code": "return_to_work", "quote": "went back to work the same day", "source": "rules"}])
    assert lowered["score"] == base["score"] - 8


def test_structured_drivers_skip_zeros():
    drivers = structured_drivers(SEED_CLAIMS[4])
    assert all(d["points"] != 0 for d in drivers)
    assert "projected_cost" not in [d["code"] for d in drivers]


def test_redaction_masks_direct_identifiers():
    note = privacy.redact("SSN 123-45-6789 call 555-0187 or email dana.r@example.com, backup (313) 555-0100")
    assert "123-45-6789" not in note
    assert "555-0187" not in note
    assert "(313) 555-0100" not in note
    assert "dana.r@" not in note
    assert "[SSN]" in note and "[PHONE]" in note and "[EMAIL]" in note
