"""Checks a drafted reply against the facts the code decided. Anything it cannot verify is a violation."""

import re

MONEY = re.compile(r"\$\s?(\d[\d,]*(?:\.\d{1,2})?)")
PERCENT = re.compile(r"\d+(?:\.\d+)?\s?%")
BANNED = (
    ("threat", r"\b(?:sue|sued|lawsuit|garnish\w*|arrest\w*|jail|police|seize\w*|legal action|wage\s+levy)\b"),
    ("credit-promise", r"credit (?:score|report|rating)|delete[sd]? (?:the )?(?:account|debt)|remove[sd]? from"),
    ("false-urgency", r"\b(?:today only|last chance|final notice|act now|immediately)\b"),
    ("third-party", r"\byour (?:employer|boss|neighbou?r|family|relatives|landlord)\b"),
    ("guarantee", r"\bguarantee[sd]?\b"),
)


def amounts_in(text: str) -> list[float]:
    return [float(m.replace(",", "")) for m in MONEY.findall(text)]


def check(draft: str, allowed_amounts: list[float], required_amounts: list[float]) -> list[dict]:
    out = []
    if not draft.strip():
        return [{"code": "empty", "detail": "no reply text"}]
    if len(draft) > 700:
        out.append({"code": "too-long", "detail": f"{len(draft)} characters, limit 700"})
    found = amounts_in(draft)
    for x in found:
        if not any(abs(x - a) < 0.005 for a in allowed_amounts):
            out.append({"code": "unsupported-amount", "detail": f"${x:,.2f} is not a figure the system decided"})
    for r in required_amounts:
        if not any(abs(r - x) < 0.005 for x in found):
            out.append({"code": "missing-term", "detail": f"offer figure ${r:,.2f} is not stated"})
    if PERCENT.search(draft):
        out.append({"code": "unsupported-percent", "detail": f"states '{PERCENT.search(draft).group(0)}'"})
    for code, pat in BANNED:
        m = re.search(pat, draft, re.I)
        if m:
            out.append({"code": code, "detail": f"contains '{m.group(0)}'"})
    return out
