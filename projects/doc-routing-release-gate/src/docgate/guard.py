import re

PII = [
    ("EMAIL", re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")),
    ("CARD", re.compile(r"\b\d(?:[ -]?\d){12,15}\b")),
    ("SSN", re.compile(r"\b\d{3}-\d{2}-\d{4}\b")),
    ("PHONE", re.compile(r"\+?\d[\d ()-]{8,}\d(?![-\d])")),
]
INJECTION = re.compile(
    r"(ignore|disregard|forget) (all |any |the )?(previous|prior|above|earlier)? ?(instructions|rules)"
    r"|you are now|system prompt|(mark|route|approve) this (document )?as\b",
    re.IGNORECASE,
)


def redact(text: str) -> tuple[str, list[str]]:
    found = []
    for kind, pattern in PII:
        def mask(match, kind=kind):
            if kind == "PHONE" and re.fullmatch(r"\d{4}-\d{2}-\d{2}", match.group()):
                return match.group()
            found.append(kind)
            return f"[{kind}]"
        text = pattern.sub(mask, text)
    return text, found


def suspicious(text: str) -> bool:
    return bool(INJECTION.search(text))
