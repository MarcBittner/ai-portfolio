import re

PATTERNS = {
    "SSN": re.compile(r"\b\d{3}-\d{2}-\d{4}\b"),
    "DOB": re.compile(r"\b(?:DOB|born)\s*:?\s*\d{1,2}/\d{1,2}/\d{2,4}", re.IGNORECASE),
    "PHONE": re.compile(r"(?<!\d)\(?\d{3}\)?[ .-]\d{3}-\d{4}(?!\d)"),
    "EMAIL": re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.]+\b"),
}


def mask(text: str) -> tuple[str, list[str]]:
    found = []
    for kind, pattern in PATTERNS.items():
        text, n = pattern.subn(f"[{kind}]", text)
        found += [kind] * n
    return text, found
