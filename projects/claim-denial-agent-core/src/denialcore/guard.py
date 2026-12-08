"""Checks a drafted appeal paragraph against the facts of the claim. Anything it cannot verify is a violation."""

import re

MONEY = re.compile(r"\$\s?(\d[\d,]*(?:\.\d{1,2})?)")
CODE_SHAPES = (r"\b\d{5}\b", r"\b[A-Z]\d{2}(?:\.\d{1,4})?\b", r"\bAUTH-\d+\b", r"\bCO-[A-Z0-9]+\b", r"\bRX-\d+\b")
BANNED = (
    ("threat", r"\b(?:sue|sued|lawsuit|litigation|attorney general|regulator\w*|report you)\b"),
    ("guarantee", r"\bguarantee[sd]?\b"),
    ("accusation", r"\b(?:fraud\w*|bad faith|negligen\w*)\b"),
    ("legal-claim", r"\b(?:HIPAA violation|breach of contract)\b"),
)


def codes_in(text: str) -> set[str]:
    return {m for pat in CODE_SHAPES for m in re.findall(pat, text)}


def check(draft: str, allowed_codes: set[str], allowed_amounts: list[float], required: list[str]) -> list[dict]:
    if not draft.strip():
        return [{"code": "empty", "detail": "no text"}]
    out = []
    if len(draft) > 600:
        out.append({"code": "too-long", "detail": f"{len(draft)} characters, limit 600"})
    for c in sorted(codes_in(draft) - allowed_codes):
        out.append({"code": "unsupported-code", "detail": f"{c} is not on this claim"})
    for m in MONEY.findall(draft):
        x = float(m.replace(",", ""))
        if not any(abs(x - a) < 0.005 for a in allowed_amounts):
            out.append({"code": "unsupported-amount", "detail": f"${x:,.2f} is not a figure on this claim"})
    for r in required:
        if r not in draft:
            out.append({"code": "missing-fact", "detail": f"'{r}' is not stated"})
    for code, pat in BANNED:
        m = re.search(pat, draft, re.I)
        if m:
            out.append({"code": code, "detail": f"contains '{m.group(0)}'"})
    if not re.search(r"\b(?:reconsider\w*|re-?review\w*|review\w*|reprocess\w*|process\w*)\b", draft, re.I):
        out.append({"code": "off-topic", "detail": "does not ask the payer to reconsider or process the claim"})
    if re.search(r"\b(?:I|my|me)\b", draft):
        out.append({"code": "wrong-voice", "detail": "the letter is from the provider's team: use 'we'"})
    if draft.rstrip()[-1] not in ".!?)":
        out.append({"code": "truncated", "detail": "ends mid-sentence"})
    return out
