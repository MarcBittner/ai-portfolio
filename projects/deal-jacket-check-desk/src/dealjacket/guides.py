"""Lender programs (made up) and retrieval over their written guidelines.

Retrieval is TF-IDF cosine over the passages: word counts, not a neural embedding model.
"""

from __future__ import annotations

import math
import re
from collections import Counter

LENDERS = {
    "A": {"name": "Lender A (prime)", "pti": 0.15, "dti": 0.45, "ltv": 1.20, "file_months": 36, "income": 2500},
    "B": {"name": "Lender B (near prime)", "pti": 0.18, "dti": 0.50, "ltv": 1.30, "file_months": 24, "income": 2000},
    "C": {"name": "Lender C (second chance)", "pti": 0.20, "dti": 0.55, "ltv": 1.40, "file_months": 6, "income": 1800},
}


def _program(key: str) -> list[dict]:
    p = LENDERS[key]
    return [
        {"id": f"{key}-pti", "title": f"{p['name']}: payment to income",
         "text": f"The monthly car payment may not exceed {p['pti']:.0%} of verified gross monthly income."},
        {"id": f"{key}-dti", "title": f"{p['name']}: debt to income",
         "text": f"All monthly debt, housing and the new payment together may not exceed {p['dti']:.0%} of "
                 "verified gross monthly income."},
        {"id": f"{key}-ltv", "title": f"{p['name']}: loan to value",
         "text": f"The amount financed may not exceed {p['ltv']:.0%} of the vehicle book value."},
        {"id": f"{key}-file", "title": f"{p['name']}: credit history and income floor",
         "text": f"The credit file must be at least {p['file_months']} months old and verified gross monthly "
                 f"income at least ${p['income']:,}."},
    ]


PASSAGES = [x for k in LENDERS for x in _program(k)] + [
    {"id": "all-income", "title": "All programs: proof of income",
     "text": "Stated income more than 10% above the pay stub is replaced by the pay stub figure. Ask for a second "
             "recent pay stub or bank statements as proof of income."},
    {"id": "all-stub", "title": "All programs: altered documents",
     "text": "A pay stub whose gross, deductions, net pay or year-to-date totals do not add up is not proof. Ask the "
             "employer to verify employment and pay."},
    {"id": "all-identity", "title": "All programs: identity red flags",
     "text": "A young credit file for an older applicant, mostly authorized user accounts, a mailbox address or a "
             "fraud alert are identity red flags. Do not send the deal until identity is verified in person."},
    {"id": "all-address", "title": "All programs: proof of residence",
     "text": "Address on the application, license and utility bill must match. A utility bill older than 60 days "
             "is not proof of residence."},
    {"id": "all-license", "title": "All programs: driver license",
     "text": "The driver license must be unexpired on the contract date, and name and date of birth must match "
             "the application."},
]

_STOP = set("the a an of to and or is are be may not it its on at as by for in from with than what how does do "
            "can i we must".split())
FLOOR = 0.12


def _words(s: str) -> list[str]:
    return [w.rstrip("s") for w in re.findall(r"[a-z0-9]+", s.lower()) if w not in _STOP]


_DOCS = [Counter(_words(p["title"] + " " + p["text"])) for p in PASSAGES]
_IDF = {w: math.log((len(_DOCS) + 1) / (sum(w in d for d in _DOCS) + 0.5)) for d in _DOCS for w in d}


def _vec(c: Counter) -> dict[str, float]:
    v = {w: n * _IDF.get(w, 0.0) for w, n in c.items()}
    size = math.sqrt(sum(x * x for x in v.values()))
    return {w: x / size for w, x in v.items()} if size else {}


_VECS = [_vec(d) for d in _DOCS]


def search(question: str, k: int = 3, lender: str = "") -> list[dict]:
    q = _vec(Counter(_words(question)))
    hits = []
    for p, v in zip(PASSAGES, _VECS):
        if lender and not p["id"].startswith((lender + "-", "all-")):
            continue
        score = sum(x * v.get(w, 0.0) for w, x in q.items())
        if score >= FLOOR:
            hits.append({**p, "score": round(score, 2)})
    return sorted(hits, key=lambda h: -h["score"])[:k]
