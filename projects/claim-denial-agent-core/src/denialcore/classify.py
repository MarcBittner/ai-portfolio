"""Denial category: a code table first, remark keywords second, the model last and only for a label from the list."""

import re

from . import llm

CATEGORIES = ("eligibility", "timely_filing", "authorization", "medical_necessity", "coding", "duplicate", "bundling", "other")

CARC = {
    "CO-27": "eligibility", "CO-31": "eligibility", "CO-29": "timely_filing", "CO-197": "authorization",
    "CO-198": "authorization", "CO-50": "medical_necessity", "CO-16": "coding", "CO-4": "coding", "CO-11": "coding",
    "CO-18": "duplicate", "CO-97": "bundling", "CO-45": "other",
}

KEYWORDS = (
    ("eligibility", r"coverage|eligib|not covered|terminated|inactive"),
    ("timely_filing", r"time limit|timely|filing (?:limit|deadline)|deadline"),
    ("authorization", r"authori[sz]ation|precert|referral"),
    ("medical_necessity", r"medical(?:ly)? necess|not necessary|experimental"),
    ("duplicate", r"duplicate|already (?:paid|processed)"),
    ("bundling", r"bundl|global (?:fee|package)|included in|incidental"),
    ("coding", r"modifier|missing information|invalid (?:code|diagnosis)|lacks information"),
)


def by_rules(carc: str, remark: str) -> str | None:
    if carc in CARC and CARC[carc] != "other":
        return CARC[carc]
    for cat, pat in KEYWORDS:
        if re.search(pat, remark, re.I):
            return cat
    return None


def classify(carc: str, remark: str, visitor: str = "") -> dict:
    cat = by_rules(carc, remark)
    if cat:
        return {"category": cat, "source": "code table" if carc in CARC else "remark keywords", "model": None}
    res = llm.complete(
        "You label insurance claim denials. Reply with exactly one label from: " + ", ".join(CATEGORIES) + ".",
        f"Denial code {carc}. Remark: {remark}\nLabel:", max_tokens=8, visitor=visitor,
    )
    word = re.sub(r"[^a-z_]", "", res.text.strip().lower().split()[0]) if res.text.strip() else ""
    if res.answered and word in CATEGORIES:
        return {"category": word, "source": "model", "model": res.to_dict()}
    return {"category": "other", "source": "fallback: model gave no valid label" if res.answered else "fallback: " + res.label,
            "model": res.to_dict()}
