"""What counts as evidence for each condition. A suggestion is allowed only when these rules pass."""

CONDITIONS = {
    "ckd": {"name": "Chronic kidney disease, stage 3", "code": "N18.30", "terms": ["kidney"],
            "lab": ("egfr", "below", 60, 2, 90), "drugs": [], "followup": "Urine albumin test and kidney recheck"},
    "hf": {"name": "Heart failure with reduced ejection fraction", "code": "I50.22",
           "terms": ["heart failure", "ejection fraction"], "lab": None, "drugs": ["furosemide"],
           "followup": "Heart failure visit within 14 days of discharge"},
    "afib": {"name": "Atrial fibrillation", "code": "I48.91", "terms": ["atrial fibrillation"], "lab": None,
             "drugs": ["apixaban", "warfarin"], "followup": "Anticoagulation check in 30 days"},
    "dm2": {"name": "Type 2 diabetes", "code": "E11.9", "terms": ["diabetes", "glucose"],
            "lab": ("a1c", "atleast", 6.5, 2, 0), "drugs": ["metformin"],
            "followup": "Eye exam, foot exam and A1c in 3 months"},
    "copd": {"name": "Chronic obstructive pulmonary disease", "code": "J44.9", "terms": ["copd"], "lab": None,
             "drugs": ["tiotropium"], "followup": "Spirometry and inhaler review"},
    "htn": {"name": "Hypertension", "code": "I10", "terms": ["hypertension"], "lab": None, "drugs": [],
            "followup": "Blood pressure check"},
}

NOT_THE_PATIENT = [
    ("family history", "about a relative"), ("sister", "about a relative"), ("brother", "about a relative"),
    ("father", "about a relative"), ("mother", "about a relative"), ("no history of", "negated"),
    ("denies", "negated"), ("rule out", "not yet diagnosed"), ("screening", "not yet diagnosed"),
]


def discounted(text: str, term: str) -> str:
    """Why a line that mentions a term is not evidence about this patient, or '' if it is."""
    low = text.lower()
    at = low.find(term)
    before = low[: at + len(term)] if at >= 0 else low
    clause = before.split(". ")[-1]
    for cue, reason in NOT_THE_PATIENT:
        if cue in clause:
            return reason
    return ""
