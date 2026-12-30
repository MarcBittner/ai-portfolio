import re

from .data import AS_OF, CONTACTS, DISCLAIMER, FUNDS

FIGURE = re.compile(r"(\d+(?:\.\d+)?(?:%| years?\b))(?:\s*\[(\w+)\])?")
PROMISE_V1 = [r"\bguaranteed?\b", r"\brisk[- ]free\b"]
PROMISE_V2 = PROMISE_V1 + [r"\bcannot lose\b", r"\bcan't lose\b", r"\bas safe as cash\b", r"\bwill (?:return|earn|grow)\b"]
NEGATED = re.compile(r"\b(?:not|no|never)\s+$")


def check(fund: str, text: str, release: int = 2) -> list[dict]:
    facts = FUNDS[fund]["facts"]
    found: list[dict] = []
    periods: set[str] = set()
    figures = 0

    def hold(rule: str, message: str, quote: str) -> None:
        found.append({"rule": rule, "message": message, "quote": quote})

    for m in FIGURE.finditer(text):
        value, ref = m.group(1), m.group(2)
        figures += 1
        if ref is None:
            if release >= 2:
                hold("uncited figure", f"{value} has no source on the fact sheet.", value)
        elif ref not in facts:
            hold("unknown source", f"{ref} is not on this fund's fact sheet.", m.group(0))
        elif facts[ref]["value"] != value:
            hold("wrong figure", f"The fact sheet says {facts[ref]['value']} for {facts[ref]['label'].lower()}, not {value}.", m.group(0))
        if ref in facts and "performance" in facts[ref]:
            periods.add(facts[ref]["performance"])
    for pattern in PROMISE_V2 if release >= 2 else PROMISE_V1:
        for m in re.finditer(pattern, text, re.I):
            if not NEGATED.search(text[: m.start()].lower()):
                hold("promise", f"“{m.group(0)}” promises an outcome.", m.group(0))
    if periods and DISCLAIMER.lower() not in text.lower():
        hold("missing warning", f"Performance needs the line: {DISCLAIMER}", "")
    if release >= 2:
        if "1y" in periods and "5y" not in periods:
            hold("one period only", "A 1-year return needs the 5-year return beside it.", "")
        if figures and AS_OF not in text:
            hold("undated figures", f"Say the date the figures are from: {AS_OF}.", "")
    return found


def audience(fund: str) -> dict:
    send, skip = [], []
    for c in CONTACTS:
        if not c["consent"]:
            skip.append({**c, "why": "no consent to marketing"})
        elif FUNDS[fund]["professional_only"] and c["type"] != "professional":
            skip.append({**c, "why": "fund is for professional investors only"})
        else:
            send.append(c)
    return {"send": send, "skip": skip}
