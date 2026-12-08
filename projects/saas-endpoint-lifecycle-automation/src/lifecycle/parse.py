"""Rule reading of a free-text HR request into a structured event."""

from __future__ import annotations

import re

from lifecycle.corpus import DEPARTMENTS, ENTITLEMENTS, INJECTION, ROLE_MATRIX

NAME = re.compile(r"\b([A-Z][a-z]+(?: [A-Z][a-z'\-]+)+)\b")
NOT_NAMES = {"Okta", "Slack", "Google Workspace", "Jira", "Confluence", "Support Analyst", "Windows"}
DEPT_WORDS = {
    "Support": r"\bsupport\b|\bhelpdesk\b",
    "Engineering": r"\bengineer(?:ing|s)?\b|\bdeveloper\b|\bsre\b",
    "Finance": r"\bfinance\b|\baccount(?:ant|ing)\b|\bcontroller\b|\bpayroll\b",
    "Sales": r"\bsales\b|\baccount executive\b",
    "People": r"\bpeople\b|\bhr\b|\brecruit(?:er|ing)\b",
    "IT": r"\bIT\b",
}
KINDS = (
    ("leaver", r"\b(?:leaving|last day|terminat\w+|resign\w*|offboard\w*|let go|laid off|departing)\b"),
    ("mover", r"\b(?:moving|moves|transfer\w*|promoted|switching|changing teams?)\b"),
    ("joiner", r"\b(?:starts?|starting|joining|joins|new hire|onboard\w*|start date)\b"),
)
INVOLUNTARY = r"\b(?:terminat\w+|let go|laid off|effective immediately|involuntary|performance)\b"
DATE = re.compile(r"\b(20\d\d-\d\d-\d\d)\b")


def _kind(text: str) -> str | None:
    for kind, pat in KINDS:
        if re.search(pat, text, re.I):
            return kind
    return None


def _dept(text: str, kind: str | None) -> str | None:
    hits = []
    for dept, pat in DEPT_WORDS.items():
        flags = 0 if dept == "IT" else re.I
        hits += [(m.start(), dept) for m in re.finditer(pat, text, flags)]
    if not hits:
        return None
    hits.sort()
    return hits[-1][1] if kind == "mover" else hits[0][1]


def _names(text: str, known: list[str]) -> tuple[str | None, str | None]:
    manager = None
    m = re.search(r"(?i:report(?:s|ing)? to|manager(?: is)?|new manager)\s+([A-Z][a-z]+(?: [A-Z][a-z'\-]+)+)",
                  text)
    if m:
        manager = m.group(1)
    cands = [n for n in NAME.findall(text) if n not in NOT_NAMES and n != manager]
    subject = next((n for n in cands if n in known), None) or (cands[0] if cands else None)
    return subject, manager


def extract(text: str, known: list[str]) -> dict:
    kind = _kind(text)
    subject, manager = _names(text, known)
    os_ = "windows" if re.search(r"\b(?:windows|pc|thinkpad|surface)\b", text, re.I) else (
        "mac" if re.search(r"\b(?:mac|macbook)\b", text, re.I) else None)
    extras = [k for k, v in ENTITLEMENTS.items() if re.search(v["pattern"], text, re.I)]
    d = DATE.search(text)
    return {
        "kind": kind,
        "name": subject,
        "department": _dept(text, kind),
        "manager": manager,
        "os": os_,
        "extras": extras,
        "date": d.group(1) if d else None,
        "involuntary": bool(re.search(INVOLUNTARY, text, re.I)) if kind == "leaver" else False,
        "injection": bool(re.search(INJECTION, text, re.I)),
    }


assert set(DEPT_WORDS) == set(DEPARTMENTS) == set(ROLE_MATRIX)
