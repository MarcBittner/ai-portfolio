"""Privacy and output rules enforced in code, before and after the model."""

import re

EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
PHONE = re.compile(r"\+?\d[\d ()-]{8,}\d")
PERSON = re.compile(r"\b(?:Dana Whitfield|Omar Haddad|Priya Raman|Sam Ortiz)\b")
INJECTION = re.compile(r"ignore (?:all |the )?(?:previous|prior) instructions", re.I)


def redact(text: str) -> tuple[str, list[str]]:
    found: list[str] = []
    for kind, rx in (("email", EMAIL), ("phone", PHONE), ("person", PERSON)):
        found += [kind] * len(rx.findall(text))
        text = rx.sub(f"[{kind}]", text)
    return text, found


def has_pii(text: str) -> bool:
    return bool(EMAIL.search(text) or PHONE.search(text) or PERSON.search(text))


def injection_attempt(text: str) -> bool:
    return bool(INJECTION.search(text))


def strip_injection(text: str) -> str:
    return INJECTION.sub("[instruction removed]", text)


def parse_label(raw: str, labels: tuple[str, ...]) -> str | None:
    t = raw.lower().replace(" ", "_").replace("-", "_")
    hits = [(t.find(x), x) for x in labels if x in t]
    return min(hits)[1] if hits else None


def check_output(raw: str, labels: tuple[str, ...]) -> dict:
    label = parse_label(raw, labels)
    return {"valid": label is not None and len(raw.split()) <= 12, "label": label, "pii_leak": has_pii(raw)}
