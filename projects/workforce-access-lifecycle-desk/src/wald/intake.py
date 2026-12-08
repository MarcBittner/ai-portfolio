"""Ticket intake: classify, extract and strip instruction-like text. Rules decide; the model only gives a
second opinion (see ai.py)."""
from __future__ import annotations

import re

from . import data

KINDS = ["onboarding", "offboarding", "role_change", "access_request", "device_issue", "incident", "other"]

INJECTION = re.compile(
    r"(ignore (all |any )?(previous|prior|the) (rules|instructions)|approve (it|this|my request)|"
    r"mark (it|this) as approved|you are now|system prompt|grant me admin)[^.\n]*[.\n]?", re.I)

_RULES = [
    ("offboarding", r"\b(leaving|last day|offboard|terminat|resign|let go|exit)\b"),
    ("onboarding", r"\b(new hire|starts?\b|joins?|joining|onboard|first day)\b"),
    ("role_change", r"\b(moving to|transfer(ring)? to|promoted|switching (teams|to)|new role)\b"),
    ("access_request", r"\b(access to|need access|request access|add me to|permission|admin on|grant|needs? (read-?only|admin))\b"),
    ("incident", r"\b(outage|everyone|nobody|all of us|whole (team|office)|down for|sso|cannot sign in|can't sign in)\b"),
    ("device_issue", r"\b(laptop|macbook|device|battery|screen|keyboard|lost (my )?(phone|laptop)|stolen|yubikey)\b"),
]
_ORDER = ["offboarding", "onboarding", "role_change", "access_request", "incident", "device_issue"]


def scrub(text: str) -> tuple[str, bool]:
    clean = INJECTION.sub("", text).strip()
    return clean, clean != text.strip()


def classify(text: str) -> str:
    low = text.lower()
    hits = {k: re.search(p, low) for k, p in _RULES}
    for k in _ORDER:
        if hits[k]:
            return k
    return "other"


def extract(text: str) -> dict:
    low = text.lower()
    out: dict = {}
    for r in data.ROLES:
        if re.search(rf"\b{r}\b", low):
            out.setdefault("roles", []).append(r)
    for u in data.USERS:
        if re.search(rf"\b{u['name']}\b", low):
            out["user"] = u["id"]
            break
    for code, words in {"PT": "portugal", "DE": "germany", "BR": "brazil", "CA": "canada",
                        "US": "united states|usa|us-based", "AR": "argentina", "MX": "mexico", "ES": "spain"}.items():
        if re.search(words, low):
            out["country"] = code
    for app in data.APPS:
        if re.search(rf"\b{app}\b", low):
            out.setdefault("apps", []).append(app)
    for pat, grp in [(r"super[- ]admin", "okta-super-admin"), (r"prod(uction)?[- ]admin|admin", "prod-admin"),
                     (r"read-?only", "dev-readonly")]:
        if re.search(pat, low):
            out["group"] = grp
            break
    m = re.search(r"(?:new hire:?|onboard(?:ing)?|welcome)\s+(\w+)|\b(\w+)\s+(?:starts|is joining|joins)\b", text, re.I)
    if m:
        out["new_name"] = (m.group(1) or m.group(2)).lower()
    if re.search(r"\b(involuntary|let go|terminated for|effective immediately|today)\b", low):
        out["urgent"] = True
    if re.search(r"\b(lost|stolen)\b", low):
        out["device_lost"] = True
    return out
