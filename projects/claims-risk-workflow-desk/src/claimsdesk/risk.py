"""Deterministic claim-risk rubric. Code sums the points; a model may only propose note signals that pass validation."""

from __future__ import annotations

from .data import ACTION_LABELS

HIGH_AT = 65
ELEVATED_AT = 40

# code -> (label, points). Negative points are protective signals found in the note.
SIGNAL_RUBRIC: dict[str, tuple[str, int]] = {
    "surgery_planned": ("Surgery planned or recommended in the note", 15),
    "attorney_involved": ("Attorney or legal representation in the note", 10),
    "opioid_or_pain_mgmt": ("Opioid or long-term pain management in the note", 10),
    "specialist_or_mri": ("Specialist referral or imaging in the note", 8),
    "prior_injury": ("Prior injury or prior claim in the note", 8),
    "delayed_report": ("Delayed reporting or missed appointments in the note", 6),
    "return_to_work": ("Return to work or light duty in the note", -8),
    "non_surgical_expected": ("No surgery expected in the note", -6),
}


def action_for(band: str) -> str:
    return {"high": "nurse_call_24h", "elevated": "adjuster_review_5d"}.get(band, "routine")


def band_for(score: int) -> str:
    if score >= HIGH_AT:
        return "high"
    if score >= ELEVATED_AT:
        return "elevated"
    return "low"


def structured_drivers(claim: dict) -> list[dict]:
    drivers: list[dict] = []

    def add(code: str, label: str, points: int, evidence: str) -> None:
        if points:
            drivers.append({"code": code, "label": label, "points": points, "source": "structured", "evidence": evidence})

    cost = claim.get("projected_medical") or 0
    if cost >= 150000:
        add("projected_cost", "Projected medical cost $150k or more", 40, f"${cost:,.0f} projected")
    elif cost >= 75000:
        add("projected_cost", "Projected medical cost $75k or more", 32, f"${cost:,.0f} projected")
    elif cost >= 25000:
        add("projected_cost", "Projected medical cost $25k or more", 20, f"${cost:,.0f} projected")
    elif cost >= 10000:
        add("projected_cost", "Projected medical cost $10k or more", 10, f"${cost:,.0f} projected")

    if claim.get("surgery_recommended"):
        add("surgery_recommended", "Surgery recommended", 18, "surgery_recommended = true")
    if claim.get("attorney_represented"):
        add("attorney_represented", "Attorney represented", 12, "attorney_represented = true")

    priors = int(claim.get("prior_claims") or 0)
    if priors >= 2:
        add("prior_claims", "Two or more prior claims", 10, f"{priors} prior claims")
    elif priors == 1:
        add("prior_claims", "One prior claim", 5, "1 prior claim")

    gap = int(claim.get("treatment_gap_days") or 0)
    if gap >= 21:
        add("treatment_gap", "Treatment gap of 21 days or more", 12, f"{gap} day gap")
    elif gap >= 7:
        add("treatment_gap", "Treatment gap of 7 days or more", 6, f"{gap} day gap")

    lost = int(claim.get("expected_lost_days") or 0)
    if lost >= 60:
        add("expected_lost_days", "Expected lost time of 60 days or more", 10, f"{lost} days expected")
    elif lost >= 30:
        add("expected_lost_days", "Expected lost time of 30 days or more", 5, f"{lost} days expected")

    conditions = list(claim.get("comorbidities") or [])
    if conditions:
        add("comorbidities", "Comorbidity factors", min(12, 6 * len(conditions)), ", ".join(conditions))

    if claim.get("injury_class") in {"spinal", "neuro"}:
        add("injury_class", "Spinal or neurological injury", 8, str(claim.get("injury_class")))
    return drivers


def signal_driver(signal: dict) -> dict | None:
    code = signal.get("code", "")
    if code not in SIGNAL_RUBRIC:
        return None
    label, points = SIGNAL_RUBRIC[code]
    return {
        "code": f"note_{code}",
        "label": label,
        "points": points,
        "source": signal.get("source", "rules"),
        "evidence": signal.get("quote", ""),
    }


def score_claim(claim: dict, signals: list[dict] | None = None) -> dict:
    """Sum the rubric for one claim. `signals` are already-validated note signals."""
    drivers = structured_drivers(claim)
    for signal in signals or []:
        driver = signal_driver(signal)
        if driver:
            drivers.append(driver)
    raw = sum(d["points"] for d in drivers)
    score = max(0, min(100, raw))
    band = band_for(score)
    action = action_for(band)
    return {
        "score": score,
        "raw_points": raw,
        "band": band,
        "action": action,
        "action_label": ACTION_LABELS[action],
        "drivers": drivers,
    }
