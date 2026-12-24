import re

PATTERNS = [
    ("EMAIL", re.compile(r"\b[\w.+-]+@[\w-]+(?:\.[\w-]+)+\b")),
    ("SSN", re.compile(r"\b(?!000|666|9\d\d)\d{3}-(?!00)\d{2}-(?!0000)\d{4}\b")),
    ("CARD", re.compile(r"\b(?:\d[ -]?){12,18}\d\b")),
    ("PHONE", re.compile(r"\b\d{3}-\d{3}-\d{4}\b")),
    ("DOB", re.compile(r"(?<=DOB )\d{2}/\d{2}/\d{4}")),
]


def luhn_ok(text: str) -> bool:
    digits = [int(c) for c in text if c.isdigit()][::-1]
    total = sum(d if i % 2 == 0 else sum(divmod(d * 2, 10)) for i, d in enumerate(digits))
    return total % 10 == 0


def redact(text: str) -> tuple[str, list[str]]:
    found: list[str] = []
    for label, pattern in PATTERNS:

        def swap(m, label=label):
            if label == "CARD" and not luhn_ok(m.group()):
                return m.group()
            found.append(label)
            return f"[{label}]"

        text = pattern.sub(swap, text)
    return text, found


def count_pii(text: str) -> int:
    return len(redact(text)[1])
