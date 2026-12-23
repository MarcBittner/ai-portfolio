"""Import checks, overtime math, help matching and the ticket investigations."""

import re

from . import data

DAILY_LIMIT = 8.0
WEEKLY_LIMIT = 40.0
MATCH_WORDS = 2


def check_import(mapping: dict[str, str], rows: list[list[str]]) -> list[dict]:
    issues = []
    used = [f for f in mapping.values() if f and f != "ignore"]
    for field in data.REQUIRED:
        if field not in used:
            issues.append(_issue(None, field, f"No column is mapped to {data.FIELDS[field]}."))
    for field in sorted({f for f in used if used.count(f) > 1}):
        issues.append(_issue(None, field, f"Two columns are mapped to {data.FIELDS[field]}."))
    if issues:
        return issues
    col = {f: data.SHEET_COLUMNS.index(c) for c, f in mapping.items() if f and f != "ignore"}
    seen: dict[str, str] = {}
    for n, row in enumerate(rows):
        emp, name, rate, job, code = (row[col[f]] for f in data.REQUIRED)
        if emp in seen:
            issues.append(_issue(n, "employee_id", f"{name} and {seen[emp]} share employee ID {emp}.", "105"))
        seen.setdefault(emp, name)
        if not rate.strip():
            issues.append(_issue(n, "rate", f"{name} has no pay rate. Payroll would pay zero.", "21.00"))
        elif not re.fullmatch(r"\d+(\.\d+)?", rate):
            fixed = re.sub(r"[^\d.]", "", rate)
            issues.append(_issue(n, "rate", f"{name}'s rate '{rate}' is text, not a number.", fixed))
        if job not in data.JOBS:
            issues.append(_issue(n, "job", f"{name} is on unknown job '{job}'.", data.JOBS[0]))
        if code not in data.COST_CODES:
            clean = code.strip()
            if clean in data.COST_CODES:
                issues.append(_issue(n, "cost_code", f"{name}'s cost code '{code}' has a stray space.", clean))
            else:
                issues.append(_issue(n, "cost_code", f"{name}'s cost code '{code}' is not set up.", "ELEC-TRIM"))
    for issue in issues:
        issue["column"] = col[issue["field"]]
    return issues


def _issue(row: int | None, field: str, text: str, suggestion: str | None = None) -> dict:
    return {"row": row, "field": field, "text": text, "suggestion": suggestion}


def split_hours(days: list[float], daily: bool) -> tuple[float, float]:
    """Return (regular, overtime). Daily overtime hours do not count again toward the weekly limit."""
    regular = overtime = 0.0
    for hours in days:
        base = min(hours, DAILY_LIMIT) if daily else hours
        overtime += hours - base
        room = max(WEEKLY_LIMIT - regular, 0.0)
        regular += min(base, room)
        overtime += max(base - room, 0.0)
    return regular, overtime


def pay(days: list[float], rate: float, daily: bool) -> dict:
    regular, overtime = split_hours(days, daily)
    return {"regular": regular, "overtime": overtime, "gross": round(rate * (regular + 1.5 * overtime), 2)}


def answer(question: str, articles: list[dict]) -> dict | None:
    words = set(re.findall(r"[a-z]+", question.lower()))
    scored = [(len(words & set(a["keywords"])), a) for a in articles]
    score, best = max(scored, key=lambda s: s[0], default=(0, None))
    return best if score >= MATCH_WORDS else None
