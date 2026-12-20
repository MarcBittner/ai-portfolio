"""Root-cause checklist for a bounced task: a symptom is not closed until a cause is named and tested."""

from lead_desk.data import PAST_BUGS

CHECKS = [
    ("reproduced", "Reproduced on a fresh case, not only reported"),
    ("cause_named", "Cause named in one sentence, with the line or setting"),
    ("regression_test", "A test that fails without the fix"),
    ("class_searched", "Searched for the same class of bug elsewhere"),
]


def review(answers: dict) -> dict:
    missing = [label for key, label in CHECKS if not answers.get(key)]
    return {"closed": not missing, "missing": missing}


def past() -> list[dict]:
    return PAST_BUGS
