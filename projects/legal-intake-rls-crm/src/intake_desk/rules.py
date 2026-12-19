"""Deterministic intake rules: case type, filing-deadline runway, conflict check, fit score. Code decides these."""
from __future__ import annotations

import re
from datetime import date

CASE_LABEL = {
    "auto_accident": "Auto collision", "slip_fall": "Slip and fall", "dog_bite": "Dog bite",
    "med_mal": "Medical malpractice", "nursing_home": "Nursing-home neglect",
    "insurance_denial": "Insurance claim denial", "lemon_law": "Lemon law", "debt_collection": "Debt collection abuse",
}

TERMS: dict[str, dict[str, int]] = {
    "auto_accident": {"rear-ended": 3, "collision": 3, "crash": 3, "car": 1, "driver": 1, "totaled": 2, "airbag": 2,
                      "intersection": 2, "whiplash": 2, "highway": 1, "red light": 2, "police report": 1},
    "slip_fall": {"slipped": 3, "wet floor": 3, "tripped": 2, "no warning sign": 3, "store": 1, "stairs": 1,
                  "parking lot": 1, "incident report": 1, "fell": 1, "icy": 2, "spilled": 2},
    "dog_bite": {"dog": 3, "bit": 3, "bitten": 3, "bite": 3, "animal control": 2, "rabies": 2, "owner": 1, "puncture": 1},
    "med_mal": {"surgery": 2, "surgeon": 3, "misdiagnosed": 3, "sponge": 3, "hospital": 1, "wrong site": 3,
                "medication error": 3, "second operation": 2, "failed to diagnose": 3, "anesthesia": 2},
    "nursing_home": {"nursing home": 3, "assisted living": 3, "bedsores": 3, "pressure sores": 3, "neglect": 2,
                     "my mother": 1, "my father": 1, "staffing": 2, "fell three times": 2},
    "insurance_denial": {"denied": 2, "denial": 3, "claim": 1, "not medically necessary": 3, "appeal": 2,
                         "coverage": 1, "adjuster": 2, "policy": 1, "bad faith": 3, "underpaid": 2},
    "lemon_law": {"lemon": 3, "transmission": 2, "dealership": 2, "repair attempts": 3, "in the shop": 3,
                  "new truck": 1, "new car": 1, "warranty": 2, "same problem": 2, "defect": 2},
    "debt_collection": {"collector": 3, "collection agency": 3, "harass": 2, "calls at work": 3, "debt": 2,
                        "already paid": 2, "cease": 2, "threatened": 1, "garnish": 2, "validation letter": 3},
}

PRACTICE = {
    "harbor": {"auto_accident", "slip_fall", "dog_bite"},
    "redwood": {"insurance_denial", "lemon_law", "debt_collection"},
    "mesa": {"med_mal", "nursing_home", "insurance_denial"},
}

# Illustrative filing windows in years for the demo. Not legal advice; a real system loads reviewed rules per state.
SOL_YEARS = {
    ("auto_accident", "CA"): 2, ("slip_fall", "CA"): 2, ("dog_bite", "CA"): 2,
    ("insurance_denial", "WA"): 3, ("lemon_law", "WA"): 3, ("debt_collection", "WA"): 1,
    ("med_mal", "AZ"): 2, ("nursing_home", "AZ"): 2, ("insurance_denial", "AZ"): 2,
}
SEVERE = ["surgery", "hospital", "fracture", "broke", "ambulance", "emergency room", "second operation", "totaled",
          "bedsores", "pressure sores", "stitches", "concussion"]
DOCS = ["police report", "photos", "incident report", "denial letter", "medical records", "receipts", "witness"]
STOP = {"that", "this", "with", "from", "have", "they", "were", "when", "what", "about", "would", "there", "their",
        "after", "which", "been", "also", "into", "them", "then", "than", "your", "just", "very", "some", "because",
        "could", "while", "still", "since", "again", "before", "only", "even", "much", "like", "said", "told", "want"}


def classify(text: str) -> dict:
    low = text.lower()
    scores: dict[str, int] = {}
    matched: dict[str, list[str]] = {}
    for ct, terms in TERMS.items():
        hit = [t for t in terms if re.search(r"\b" + re.escape(t), low)]
        if hit:
            scores[ct] = sum(terms[t] for t in hit)
            matched[ct] = hit
    if not scores:
        return {"case_type": None, "confidence": 0.0, "scores": {}, "matched": []}
    ranked = sorted(scores.items(), key=lambda kv: (-kv[1], kv[0]))
    top, top_s = ranked[0]
    second_s = ranked[1][1] if len(ranked) > 1 else 0
    total = sum(scores.values())
    conf = round(top_s / total, 2)
    if top_s < 3 or top_s == second_s:
        return {"case_type": None, "confidence": conf, "scores": scores, "matched": matched.get(top, [])}
    return {"case_type": top, "confidence": conf, "scores": scores, "matched": matched[top]}


def add_years(d: date, years: int) -> date:
    try:
        return d.replace(year=d.year + years)
    except ValueError:
        return d.replace(year=d.year + years, day=28)


def deadline(case_type: str | None, state: str, incident: date | None, as_of: date) -> dict:
    years = SOL_YEARS.get((case_type, state)) if case_type else None
    if years is None or incident is None:
        return {"deadline": None, "days_left": None, "status": "unknown", "years": years}
    d = add_years(incident, years)
    left = (d - as_of).days
    status = "expired" if left < 0 else "urgent" if left < 90 else "ok"
    return {"deadline": d.isoformat(), "days_left": left, "status": status, "years": years}


_SUFFIX = re.compile(r"\b(inc|llc|co|company|corp|corporation|insurance|insurers|group|mutual|of|the)\b")


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", _SUFFIX.sub(" ", re.sub(r"[^a-z0-9 ]", " ", s.lower()))).strip()


def conflicts(party: str | None, registry: list[dict]) -> list[dict]:
    if not party:
        return []
    p = _norm(party)
    out = []
    for r in registry:
        q = _norm(r["party"])
        if p and q and (p == q or p in q or q in p):
            out.append(r)
    return out


def fit_score(firm_slug: str, case_type: str | None, sol: dict, text: str) -> dict:
    low = text.lower()
    parts = []
    in_practice = bool(case_type and case_type in PRACTICE.get(firm_slug, set()))
    parts.append({"name": "Practice area fit", "points": 40 if in_practice else 0, "max": 40,
                  "why": "case type is one this firm takes" if in_practice else "case type unclear or outside this firm's practice"})
    left = sol["days_left"]
    runway = 0 if left is None or left < 0 else 25 if left >= 365 else 18 if left >= 180 else 10 if left >= 90 else 4
    parts.append({"name": "Filing-window runway", "points": runway, "max": 25,
                  "why": {"expired": "deadline already passed", "unknown": "no rule for this case type and state"}.get(
                      sol["status"], f"{left} days left")})
    sev = [w for w in SEVERE if w in low]
    parts.append({"name": "Severity signals", "points": min(20, 7 * len(sev)), "max": 20,
                  "why": ", ".join(sev) if sev else "none mentioned"})
    docs = [w for w in DOCS if w in low]
    parts.append({"name": "Documents on hand", "points": min(15, 5 * len(docs)), "max": 15,
                  "why": ", ".join(docs) if docs else "none mentioned"})
    return {"score": sum(p["points"] for p in parts), "parts": parts}


def keywords(text: str, limit: int = 14) -> list[str]:
    counts: dict[str, int] = {}
    for w in re.findall(r"[a-z]{4,}", text.lower()):
        if w not in STOP:
            counts[w] = counts.get(w, 0) + 1
    return [w for w, _ in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))[:limit]]
