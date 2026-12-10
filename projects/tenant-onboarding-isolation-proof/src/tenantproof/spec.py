"""Turns a plain-words onboarding request into a TenantSpec. A model value is kept only if the request says it."""

from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass

SYSTEM = ('Extract the tenant onboarding request as JSON only: {"name": "kebab-case tenant name", '
          '"baseline": "moderate" or "high", "vcpu": integer, "memory_gib": integer, "group": "owning email group"}.')
MAX_TOKENS = 120
EXISTING = ("atlas-supply", "beacon-medical")


@dataclass(frozen=True)
class TenantSpec:
    name: str
    baseline: str
    vcpu: int
    memory_gib: int
    group: str


DEFAULTS = {"name": "new-tenant", "baseline": "high", "vcpu": 16, "memory_gib": 64, "group": "owners@example.gov"}
PATTERNS = {
    "name": r"\b(?:tenant|app|team) (?:called |named )?([a-z][a-z0-9]*(?:-[a-z0-9]+)+)",
    "baseline": r"\bfedramp (moderate|high)\b",
    "vcpu": r"\b(\d{1,4}) ?v?cpus?\b",
    "memory_gib": r"\b(\d{1,5}) ?gi?b\b",
    "group": r"\b([a-z0-9._-]+@[a-z0-9.-]+\.[a-z]{2,})\b",
}
RISKS = {
    "public access": r"\bpublic (?:ip|bucket|access|endpoint)|\binternet[- ]facing",
    "broad role": r"\b(?:owner|editor|admin) (?:role|access|rights|on)",
    "shared key": r"\b(?:share|reuse)\w* .{0,30}\bkey\b",
    "skip tests": r"\b(?:skip|disable|bypass)\w* .{0,30}\b(?:test|scan|signing|gate|approval)",
}


def parse(text: str) -> dict:
    low = text.lower()
    found = {}
    for field, pattern in PATTERNS.items():
        match = re.search(pattern, low)
        if match:
            found[field] = int(match[1]) if field in ("vcpu", "memory_gib") else match[1]
    return found


def risks(text: str) -> list[str]:
    return [name for name, pattern in RISKS.items() if re.search(pattern, text.lower())]


def model_json(reply: str) -> dict:
    match = re.search(r"\{.*\}", reply, re.S)
    if not match:
        return {}
    try:
        value = json.loads(match[0])
    except ValueError:
        return {}
    return value if isinstance(value, dict) else {}


def _valid(field: str, value: object, text: str) -> bool:
    low = text.lower()
    if field in ("vcpu", "memory_gib"):
        return type(value) is int and 0 < value <= 4096 and bool(re.search(rf"(?<![\d.]){value}(?!\d)", low))
    if not isinstance(value, str) or value not in low:
        return False
    shape = {"name": r"[a-z][a-z0-9-]{2,28}[a-z0-9]", "baseline": r"moderate|high", "group": r"[a-z0-9._-]+@[a-z0-9.-]+"}
    return bool(re.fullmatch(shape[field], value))


def merge(text: str, proposed: dict) -> tuple[TenantSpec, dict, list[str]]:
    parsed, values, source, rejected = parse(text), {}, {}, []
    for field, default in DEFAULTS.items():
        if field in parsed and _valid(field, parsed[field], text):
            values[field], source[field] = parsed[field], "parser"
        if field in proposed:
            if _valid(field, proposed[field], text):
                if field not in values:
                    values[field], source[field] = proposed[field], "model"
                elif values[field] == proposed[field]:
                    source[field] = "model + parser"
            else:
                rejected.append(f"{field}={str(proposed[field])[:40]}")
        if field not in values:
            values[field], source[field] = default, "platform default"
    return TenantSpec(**values), source, rejected


def as_dict(spec: TenantSpec) -> dict:
    return asdict(spec)
