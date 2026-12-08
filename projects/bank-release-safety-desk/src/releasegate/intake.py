"""Plain-English change request to a change spec, with the sentence each field came from."""

from __future__ import annotations

import re

MAX_TEXT = 4000
PRICE_PER_HOUR = {"m5.large": 0.096, "m5.xlarge": 0.192, "m5.2xlarge": 0.384, "m5.4xlarge": 0.768}
DAYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")
MULT = {"thousand": 1_000, "k": 1_000, "million": 1_000_000, "m": 1_000_000}
EMPTY = {
    "service": "change", "version": None, "migration": False, "destructive": False, "expand_contract": False,
    "rows": None, "test_rows": None, "load_tested": False, "scope": "unstated", "tenants": None, "day": None,
    "hour": None, "month_end": False, "iam_wide": False, "rollback": None, "flag": False, "cost_delta": 0.0,
    "cost_tagged": False,
}


class IntakeError(ValueError):
    pass


def _sentences(text: str) -> list[str]:
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+", text) if s.strip()]


def _count(num: str, unit: str | None) -> int:
    return int(float(num) * MULT.get((unit or "").lower(), 1))


def extract(text: str) -> tuple[dict, dict]:
    text = " ".join(text.split())
    if not text:
        raise IntakeError("write a change request first")
    if len(text) > MAX_TEXT:
        raise IntakeError("request too long")
    spec = dict(EMPTY)
    ev: dict[str, str] = {}
    sents = _sentences(text)

    def find(field: str, pattern: str, flags=re.I):
        for s in sents:
            m = re.search(pattern, s, flags)
            if m:
                ev.setdefault(field, s)
                return m
        return None

    if m := find("service", r"\b([a-z][a-z0-9]*(?:-[a-z0-9]+)+)\b"):
        spec["service"] = m.group(1).lower()
    if m := find("version", r"\bv(\d+(?:\.\d+)+)\b"):
        spec["version"] = m.group(1)
    if find("migration", r"migration|schema change(?!\W)|alter table|add\w* a [\w ]*column"):
        spec["migration"] = not re.search(r"no (?:code or )?schema change", ev["migration"], re.I)
    if spec["migration"]:
        if find("destructive", r"not null|drops?\b[^.]*\b(?:column|index|table)|renames?\b"):
            spec["destructive"] = True
        if find("expand_contract", r"expand[/ -]contract|backward[- ]compatible|nullable"):
            spec["expand_contract"], spec["destructive"] = True, False
        if m := find("rows", r"table[^.]*?(\d+(?:\.\d+)?)\s*(million|thousand|k|m)?\s+rows"):
            spec["rows"] = _count(m.group(1), m.group(2))
        if m := find("test_rows", r"tested[^.]*?(\d+(?:\.\d+)?)\s*(million|thousand|k|m)?\s+rows"):
            spec["test_rows"] = _count(m.group(1), m.group(2))
    if find("load_tested", r"under load|load[- ]test"):
        spec["load_tested"] = True
    if m := find("scope", r"\b(?:all|every)\s+(?:(\d+)\s+)?(?:bank\s+)?tenants?|at once"):
        spec["scope"] = "all"
        spec["tenants"] = int(m.group(1)) if m.group(1) else None
    if find("scope", r"tenant ring|\bpilot\b|\brings?\b|canary"):
        spec["scope"] = "rings"
    elif find("scope", r"one (?:bank )?tenant|single (?:bank )?tenant|single bank"):
        spec["scope"] = "one"
    if m := find("day", r"\b(mon|tues?|wed(?:nes)?|thu(?:rs)?|fri|sat(?:ur)?|sun)(?:day)?\b"):
        spec["day"] = m.group(1).lower()[:3]
        if m2 := re.search(r"(\d{1,2})(?::(\d{2}))?\s*(am|pm)", ev["day"], re.I):
            h = int(m2.group(1)) % 12 + (12 if m2.group(3).lower() == "pm" else 0)
            spec["hour"] = h
    if find("month_end", r"month[- ]end|quarter[- ]end|last (?:two )?business days?"):
        spec["month_end"] = True
    if find("iam_wide", r"iam:\*|administratoraccess|\*:\*|wildcard"):
        spec["iam_wide"] = True
    if find("rollback", r"roll ?back|revert"):
        spec["rollback"] = "tested" if re.search(r"tested|rehears|drilled", ev["rollback"], re.I) else "untested"
    if find("flag", r"feature flag|dark launch|behind a flag"):
        spec["flag"] = True
    cost = 0.0
    for s in sents:
        for n, kind in re.findall(r"(\d+)\s+(m5\.(?:large|xlarge|2xlarge|4xlarge))", s, re.I):
            cost += int(n) * PRICE_PER_HOUR[kind.lower()] * 730
            ev.setdefault("cost_delta", s)
        if m := re.search(r"\$([\d,]+)\s*(?:a|per|/)\s*month", s, re.I):
            cost += float(m.group(1).replace(",", ""))
            ev.setdefault("cost_delta", s)
    spec["cost_delta"] = round(cost, 2)
    if find("cost_tagged", r"cost (?:owner|tag)"):
        spec["cost_tagged"] = True
    return spec, ev
