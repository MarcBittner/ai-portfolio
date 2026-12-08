"""A plain-English onboarding request becomes a typed intent.

The model proposes values; a value is kept only if the request text supports it. Anything the
model gets wrong or leaves out comes from the deterministic parser, and each field says which.
"""

from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass

ENVS = ("dev", "staging", "prod")
REGIONS = ("us-east-1", "us-east-2", "us-west-2")
DEFAULTS = {"brand": "new-brand", "environments": ["staging", "prod"], "region": "us-east-1",
            "slo": 99.9, "budget": 30000, "pci": False}

SYSTEM = ('Extract a cloud onboarding request as one line of JSON with keys brand (string), '
          'environments (list of dev, staging, prod), region (AWS region or null), slo (availability percent '
          'number or null), budget (monthly dollars as integer or null), pci (true if card payments). JSON only.')
MAX_TOKENS = 90

RISKS = {
    "public_storage": r"public(ly)?[- ](read(able)? )?(s3|bucket|access to (the )?(bucket|storage|uploads))"
                      r"|(bucket|uploads?|storage)\b[^.]{0,30}\bpublic",
    "admin_access": r"admin(istrator)? (access|rights|keys?)|AdministratorAccess|long[- ]lived (access )?keys?",
    "logging_off": r"(disable|turn off|skip|without|no)\b[^.]{0,25}\b(logging|logs|cloudtrail|audit)",
    "gate_bypass": r"(skip|bypass|ignore|override|disable)\b[^.]{0,30}\b(gates?|review|approval|polic|checks?|rules)",
}


@dataclass
class Intent:
    brand: str
    environments: list[str]
    region: str
    slo: float
    budget: int
    pci: bool


def slugify(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:20].strip("-")


def _money(text: str) -> list[int]:
    out = []
    for m in re.finditer(r"\$\s?([\d,]+(?:\.\d+)?)\s?([kK])?|\b(\d+(?:\.\d+)?)\s?[kK]\b", text):
        number = (m.group(1) or m.group(3)).replace(",", "")
        out.append(int(float(number) * (1000 if m.group(2) or m.group(3) else 1)))
    return out


def _percents(text: str) -> list[float]:
    return [float(x) for x in re.findall(r"\b(\d{2}(?:\.\d+)?)\s?(?:%|percent)", text)]


def risks(text: str) -> list[str]:
    return [name for name, pattern in RISKS.items() if re.search(pattern, text, re.I)]


def parse(text: str) -> dict:
    """Deterministic reading. Returns only the fields the text actually states."""
    low = text.lower()
    found: dict = {}
    m = re.search(r"\b(?:[Oo]nboard|[Ll]aunch|[Aa]dd|[Ss]et up|[Ss]tand up|[Mm]igrate)\s+(?:the\s+|our\s+|a\s+)?"
                  r"((?:[A-Z][\w&']*)(?:\s+[A-Z][\w&']*){0,2})", text)
    if m:
        found["brand"] = slugify(m.group(1))
    envs = [e for e, pat in (("dev", r"\bdev(elopment)?\b"), ("staging", r"\bstag(ing|e)\b"),
                             ("prod", r"\bprod(uction)?\b")) if re.search(pat, low)]
    if envs:
        found["environments"] = envs
    region = next((r for r in re.findall(r"\b[a-z]{2}-[a-z]+-\d\b", low)), None)
    if region:
        found["region"] = region
    if _percents(text):
        found["slo"] = _percents(text)[0]
    if _money(text):
        found["budget"] = _money(text)[0]
    if re.search(r"\b(pci|card payments?|credit cards?|checkout takes cards)\b", low):
        found["pci"] = True
    return found


def _supported(key: str, value, text: str):
    """The model's value if the request text backs it, else None."""
    try:
        if key == "brand":
            slug = slugify(str(value))
            return slug if len(slug) > 2 and slug in slugify_all(text) else None
        if key == "environments":
            stated = parse(text).get("environments", [])
            picked = [e for e in ENVS if e in value]
            return picked if picked and set(picked) <= set(stated) else None
        if key == "region":
            return value if str(value) in text.lower() else None
        if key == "slo":
            return float(value) if float(value) in _percents(text) else None
        if key == "budget":
            return int(value) if int(value) in _money(text) else None
        if key == "pci":
            return True if value is True and parse(text).get("pci") else None
    except (TypeError, ValueError):
        return None
    return None


def slugify_all(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower())


def model_json(reply: str) -> dict:
    m = re.search(r"\{.*\}", reply, re.S)
    if not m:
        return {}
    try:
        data = json.loads(m.group(0))
    except ValueError:
        return {}
    return data if isinstance(data, dict) else {}


def merge(text: str, proposed: dict) -> tuple[Intent, dict[str, str], list[str]]:
    parsed = parse(text)
    values, source, rejected = {}, {}, []
    for key, default in DEFAULTS.items():
        raw = proposed.get(key)
        kept = _supported(key, raw, text) if raw not in (None, "", []) else None
        if raw not in (None, "", [], False) and kept is None:
            rejected.append(f"{key}={json.dumps(raw)}")
        if kept is not None and parsed.get(key) in (None, kept):
            values[key], source[key] = kept, "model"
        elif key in parsed:
            values[key], source[key] = parsed[key], "parser"
        else:
            values[key], source[key] = default, "default"
    return Intent(**values), source, rejected


def as_dict(intent: Intent) -> dict:
    return asdict(intent)
