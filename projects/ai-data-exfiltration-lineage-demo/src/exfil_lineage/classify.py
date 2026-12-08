"""Content classifier: what a tagging pass finds by reading the bytes alone."""

import re

LEVEL = {
    "secrets": 4,
    "customer-pii": 3,
    "source-code": 3,
    "financial-nonpublic": 3,
    "hr-confidential": 3,
    "internal-confidential": 2,
}

_SECRET = re.compile(
    r"AKIA[0-9A-Z]{16}|-----BEGIN (?:RSA |EC )?PRIVATE KEY-----"
    r"|(?:api[_-]?key|secret|token)\s*[=:]\s*\S{12,}",
    re.I,
)
_SSN = re.compile(r"\b\d{3}-\d{2}-\d{4}\b")
_CARD = re.compile(r"\b(?:\d[ -]?){13,19}\b")
_EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
_FIN = re.compile(
    r"\b(?:not yet public|material non-public|mnpi|revenue guidance|term sheet"
    r"|acquisition target)\b",
    re.I,
)
_HR = re.compile(r"\b(?:salary|comp band|base pay)\b", re.I)
_EMP = re.compile(r"\bEMP-\d{4}\b")
_CODE_LINE = re.compile(r"^\s*(?:def |class |import |from \S+ import |function |const |return )", re.M)
_INTERNAL = re.compile(r"\b(?:internal only|do not distribute|roadmap)\b", re.I)


def luhn(number: str) -> bool:
    digits = [int(c) for c in number if c.isdigit()]
    if not 13 <= len(digits) <= 19:
        return False
    total = 0
    for i, d in enumerate(reversed(digits)):
        if i % 2:
            d *= 2
            d -= 9 if d > 9 else 0
        total += d
    return total % 10 == 0


def classify(text: str) -> set[str]:
    labels: set[str] = set()
    if _SECRET.search(text):
        labels.add("secrets")
    if (
        _SSN.search(text)
        or len(_EMAIL.findall(text)) >= 3
        or any(luhn(m.group()) for m in _CARD.finditer(text))
    ):
        labels.add("customer-pii")
    if _FIN.search(text):
        labels.add("financial-nonpublic")
    if _HR.search(text) and _EMP.search(text):
        labels.add("hr-confidential")
    if len(_CODE_LINE.findall(text)) >= 3:
        labels.add("source-code")
    if _INTERNAL.search(text):
        labels.add("internal-confidential")
    return labels


def top_level(labels: set[str]) -> int:
    return max((LEVEL[x] for x in labels), default=0)
