"""Replace personal data and secrets with placeholders before text goes to an AI model.

Detected values are never returned; the result carries placeholders and counts only.
"""
import re

RULES = [
    ("SECRET", "secret key", re.compile(r"\b(?:AKIA[0-9A-Z]{16}|sk-[A-Za-z0-9]{20,}|Bearer\s+[A-Za-z0-9._\-]{16,})")),
    ("EMAIL", "email address", re.compile(r"\b[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}\b")),
    ("SSN", "U.S. Social Security number", re.compile(r"\b\d{3}-\d{2}-\d{4}\b")),
    ("SIN", "Canadian Social Insurance Number", re.compile(r"\b\d{3}[ -]\d{3}[ -]\d{3}\b")),
    ("CARD", "payment card number", re.compile(r"\b(?:\d[ -]?){13,18}\d\b")),
    ("PHONE", "phone number", re.compile(r"(?<!\d)(?:\+?1[ .-]?)?(?:\(\d{3}\)[ .-]?|\d{3}[ .-])\d{3}[ .-]\d{4}(?!\d)")),
]


def _luhn(digits: str) -> bool:
    total = 0
    for i, ch in enumerate(reversed(digits)):
        n = int(ch)
        if i % 2:
            n = n * 2 - 9 if n * 2 > 9 else n * 2
        total += n
    return total % 10 == 0


def redact(text: str) -> dict:
    taken: list[tuple[int, int, str]] = []
    for label, _, rx in RULES:
        for m in rx.finditer(text):
            if label == "CARD" and not _luhn(re.sub(r"\D", "", m.group(0))):
                continue
            if any(m.start() < e and s < m.end() for s, e, _ in taken):
                continue
            taken.append((m.start(), m.end(), label))
    taken.sort()
    out, pos = [], 0
    for s, e, label in taken:
        out.append(text[pos:s])
        out.append(f"[{label}]")
        pos = e
    out.append(text[pos:])
    counts = {}
    for _, _, label in taken:
        counts[label] = counts.get(label, 0) + 1
    names = {label: name for label, name, _ in RULES}
    return {"text": "".join(out), "found": sum(counts.values()),
            "counts": [{"label": k, "what": names[k], "count": v} for k, v in counts.items()]}


SAMPLE = (
    "Hi team, closing for the Alvarez file moves up to Friday. Buyer Maria Alvarez (maria.alvarez@example.com, 415-555-0134) "
    "sent her SSN 123-45-6789 and the card for the earnest money, 4111 1111 1111 1111, by mistake in the chat. "
    "Her co-signer in Toronto gave SIN 046 454 286. Please summarise what is still missing for escrow. "
    "Deploy key used for the document service: AKIAIOSFODNN7EXAMPLE."
)
