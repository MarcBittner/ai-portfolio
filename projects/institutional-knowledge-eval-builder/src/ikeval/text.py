from __future__ import annotations

import re

STOP = frozenset({
    "a", "an", "the", "of", "to", "for", "in", "on", "at", "by", "be", "is", "are", "was", "were", "and", "or", "if",
    "that", "this", "with", "as", "it", "its", "must", "may", "should", "can", "what", "who", "how", "which", "when",
    "does", "do", "not", "than", "from", "any"})
DUR = re.compile(r"\b(\d+) ((?:business |calendar )?(?:days?|hours?|minutes?|months?))\b")
AMT = re.compile(r"\$\d[\d,]*")
PCT = re.compile(r"\b\d+(?:\.\d+)?%")
APPR = re.compile(r"\b(?:requires? (?:review|approval|sign-off) by|(?:is|are) approved by|"
                  r"(?:reviewed|signed off) by|approval by) the ([a-z][a-z ]*?)(?= before| every| each| and|[.,;]|$)")
CUES = {
    "duration": r" (?:within|no later than|(?:for|of) at least|after) ",
    "amount": r" (?:above|over|below|under|up to|more than|less than|exceeding) ",
    "rate": r" (?:at or below|at least|no more than|up to|of) ",
    "approver": r" (?:requires?|are approved|is approved|are reviewed|is reviewed|approval by) ",
}


def sentences(text: str) -> list[str]:
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+", text) if s.strip()]


def _stem(w: str) -> str:
    for suf in ("ing", "ed", "es", "s"):
        if w.endswith(suf) and len(w) - len(suf) >= 4:
            return w[: -len(suf)]
    return w


def tokens(text: str) -> list[str]:
    out = []
    for w in re.findall(r"[a-z0-9]+", text.lower()):
        if w in STOP:
            continue
        out.append(_stem(w))
    return out


def norm(v: str) -> str:
    v = v.lower().strip().rstrip(".")
    v = re.sub(r"\b(\d+) (business |calendar )?(day|hour|minute|month)s?\b", r"\1 \2\3", v)
    return re.sub(r"\s+", " ", v)


def values(sentence: str) -> list[tuple[str, str]]:
    s = sentence
    out: list[tuple[str, str]] = []
    for m in DUR.finditer(s):
        out.append(("duration", m.group(0)))
    out += [("amount", m.group(0)) for m in AMT.finditer(s)]
    out += [("rate", m.group(0)) for m in PCT.finditer(s)]
    out += [("approver", m.group(1).strip().lower()) for m in APPR.finditer(s.lower())]
    return out


def lead(sentence: str, kind: str) -> str:
    m = re.search(CUES[kind], sentence)
    return (sentence[: m.start()] if m else sentence).strip().rstrip(".")


PREFIX = {"what is the time limit": "duration", "what dollar threshold": "amount",
          "what percentage": "rate", "who must approve": "approver"}


def question_kind(q: str) -> str | None:
    ql = q.lower()
    for p, k in PREFIX.items():
        if ql.startswith(p):
            return k
    if re.search(r"\bwho\b|sign off|approv|review", ql):
        return "approver"
    if re.search(r"how (long|many|fast|quickly)|time limit|deadline|days|hours|minutes", ql):
        return "duration"
    if re.search(r"how much|dollar|amount|threshold|\$|maximum|copay", ql):
        return "amount"
    if re.search(r"percent|rate|%|poverty|range", ql):
        return "rate"
    return None


def masked(sentence: str, value: str) -> str:
    return sentence.replace(value, "___", 1).rstrip(".")
