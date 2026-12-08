"""Deterministic fact extraction. Every fact keeps the sentence it came from."""

from __future__ import annotations

import re

COMPLIANCE = {
    "soc2": r"\bsoc[ -]?2\b",
    "hipaa": r"\bhipaa\b",
    "pci": r"\bpci(?:-dss)?\b|\bcard data\b|\bcredit cards?\b",
    "gdpr": r"\bgdpr\b",
    "ferpa": r"\bferpa\b",
}
DATA = {
    "phi": r"\bphi\b|\bpatients?\b|\bmedical records?\b|\bdiagnos\w+|\bclinical\b|\bhealth information\b",
    "pii": r"\bpii\b|\bpersonal data\b|\bemail addresses\b|\bhome address\b|\bsocial security\b|\bdate of birth\b",
    "payments": r"\bpayments?\b|\bbank accounts?\b|\bach\b|\bpayouts?\b|\bcredit cards?\b",
}
PLATFORMS = {
    "web": r"\bweb (?:app|dashboard|portal)\b|\bdashboard\b|\bbrowser\b",
    "mobile": r"\b(?:mobile|ios|android|iphone|phones?)\b",
    "iot": r"\b(?:iot|sensors?|devices?|mqtt|firmware)\b",
}
AI = r"\b(?:ai|llm|machine learning|summar(?:y|i[sz]\w+)|classif\w+|copilot)\b|\bdraft\b|\bread each\b"
TENANT = (
    r"\beach (?:customer|clinic|organi[sz]ation|team|client)\b|\bmulti-?tenant\b"
    r"|\bseparate (?:accounts|workspaces)\b"
)
NEGATION = re.compile(
    r"\b(?:no|not|never|without|don't|do not|doesn't|isn't|aren't|out of scope|skip)\b[^.;]{0,40}$"
)
DEADLINE_CONTEXT = re.compile(r"\b(?:launch|demo|ship|deadline|deliver|mvp|go-live|live|investor)\b")
SCALE = re.compile(
    r"(\d[\d,]*(?:\.\d+)?)\s?(k|thousand)?\s+(?:[a-z]+\s+)?"
    r"(users|devices|clinics|customers|patients|sensors|accounts|homes)\b"
)
NUMWORD = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6}
TEAM = re.compile(
    r"\b(\d+|one|two|three|four|five|six)\s+(?:full-time\s+)?(?:engineers?|developers?)\b"
)
DEADLINE = re.compile(r"\b(\d+)\s*(weeks?|months?)\b")


def sentences(text: str) -> list[str]:
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+|\n+", text) if s.strip()]


def _hits(text: str, lexicon: dict[str, str]) -> list[dict[str, str]]:
    found: dict[str, str] = {}
    for sent in sentences(text):
        low = sent.lower()
        for key, pat in lexicon.items():
            if key in found:
                continue
            for m in re.finditer(pat, low):
                if not NEGATION.search(low[: m.start()]):
                    found[key] = sent
                    break
    return [{"name": k, "quote": v} for k, v in found.items()]


def extract(text: str) -> dict:
    sents = sentences(text)
    ai = next((s for s in sents if (m := re.search(AI, s.lower())) and not NEGATION.search(s.lower()[: m.start()])), None)
    tenant = next((s for s in sents if re.search(TENANT, s.lower())), None)

    scale = None
    for s in sents:
        for m in SCALE.finditer(s.lower()):
            n = float(m.group(1).replace(",", "")) * (1000 if m.group(2) else 1)
            if scale is None or n > scale["value"]:
                scale = {"value": int(n), "unit": m.group(3), "quote": s}

    weeks = None
    for s in sents:
        if DEADLINE_CONTEXT.search(s.lower()):
            m = DEADLINE.search(s.lower())
            if m:
                n = int(m.group(1))
                weeks = {"value": n * 4 if m.group(2).startswith("month") else n, "quote": s}
                break

    team = None
    for s in sents:
        m = TEAM.search(s.lower())
        if m:
            g = m.group(1)
            team = {"value": int(g) if g.isdigit() else NUMWORD[g], "quote": s}
            break

    platforms = _hits(text, PLATFORMS)
    return {
        "compliance": _hits(text, COMPLIANCE),
        "data": _hits(text, DATA),
        "platforms": platforms,
        "ai": {"quote": ai} if ai else None,
        "multi_tenant": {"quote": tenant} if tenant else None,
        "scale": scale,
        "deadline_weeks": weeks,
        "team": team,
    }


def names(facts: dict, group: str) -> set[str]:
    return {f["name"] for f in facts[group]}
