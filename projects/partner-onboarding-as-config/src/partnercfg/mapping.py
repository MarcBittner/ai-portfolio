"""Versioned mapping strategies, the value checks every proposal must pass, and the promotion gate."""

from __future__ import annotations

import json
import re
from datetime import datetime
from pathlib import Path

import yaml

from . import llm
from .engine import REQUIRED

DATA = Path(__file__).parent / "data"
DATE_FORMATS = ["%Y-%m-%d", "%m/%d/%Y", "%d.%m.%Y", "%Y%m%d"]
EMPLOYMENT_WORDS = r"(ft|pt|ct|f|p|full.?time|part.?time|contract(or)?|salaried|hourly)"
DECIDES_ELIGIBILITY = {"hire_date", "employment", "state", "pet_age"}
# Assumed price for the cost estimate, not a vendor quote.
USD_PER_MILLION_TOKENS = 3.0


def versions() -> dict:
    return yaml.safe_load((DATA / "prompts.yaml").read_text())


def labelled() -> list[dict]:
    return yaml.safe_load((DATA / "labelled.yaml").read_text())


def date_format_of(values: list[str]) -> str | None:
    for fmt in DATE_FORMATS:
        try:
            for v in values:
                datetime.strptime(v, fmt)
            return fmt
        except ValueError:
            continue
    return None


def value_check(field: str, values: list[str]) -> bool:
    vals = [v.strip() for v in values if v.strip()]
    if not vals:
        return False
    if field == "hire_date":
        return date_format_of(vals) is not None
    if field == "state":
        return all(re.fullmatch(r"[A-Z]{2}", v) for v in vals) and not all(v in ("FT", "PT", "CT") for v in vals)
    if field == "pet_age":
        return all(v.isdigit() and int(v) <= 30 for v in vals)
    if field == "pet_species":
        return all(v.lower() in ("dog", "cat", "canine", "feline", "k9", "d", "c") for v in vals)
    if field == "employment":
        return len({v.lower() for v in vals}) <= 4 and all(
            re.fullmatch(EMPLOYMENT_WORDS, v.lower()) for v in vals)
    if field == "member_id":
        return len(set(vals)) >= max(1, len(vals) - 1) and all(any(c.isdigit() for c in v) for v in vals)
    return True


def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]", "", s.lower())


def by_rules(version: dict, columns: dict[str, list[str]]) -> dict[str, str]:
    """Deterministic strategy for a version: column name per field, only where it has an answer."""
    out: dict[str, str] = {}
    used: set[str] = set()
    for field in version.get("order", REQUIRED):
        hints = version["hints"].get(field, [])
        loose = version.get("match") == "contains"
        for column, values in columns.items():
            name = _norm(column)
            hit = any(h in name for h in hints) if loose else name in hints
            if column in used or not hit:
                continue
            if version.get("check_values") and not value_check(field, values):
                continue
            out[field] = column
            used.add(column)
            break
    if version.get("check_values"):
        for field in version.get("infer_from_values", []):
            if field in out:
                continue
            fits = [c for c, v in columns.items() if c not in used and value_check(field, v)]
            if len(fits) == 1:
                out[field] = fits[0]
                used.add(fits[0])
    return out


def prompt_text(version: dict, columns: dict[str, list[str]]) -> str:
    lines = [f"- {c}: {', '.join(v[:2])}" for c, v in columns.items()]
    return (version["prompt"].strip() + "\nFields: " + ", ".join(REQUIRED) + "\nColumns with sample values:\n"
            + "\n".join(lines))


def propose(version_id: str, columns: dict[str, list[str]], visitor: str, use_model: bool) -> dict:
    version = versions()[version_id]
    prompt = prompt_text(version, columns)
    answer = llm.chat("Reply with one JSON object and nothing else.", prompt, visitor, 160) if use_model else None
    picks: dict = {}
    if answer and answer["text"]:
        found = re.search(r"\{.*\}", answer["text"], re.S)
        try:
            picks = json.loads(found.group(0)) if found else {}
        except ValueError:
            picks = {}
    rules = by_rules(version, columns)
    used: set[str] = set()
    fields, refused = {}, []
    for field in REQUIRED:
        pick = picks.get(field) if isinstance(picks, dict) else None
        if isinstance(pick, str):
            if pick not in columns:
                refused.append(f"{field}: '{pick}' is not a column in this file")
            elif pick in used:
                refused.append(f"{field}: '{pick}' is already used")
            elif not value_check(field, columns[pick]):
                refused.append(f"{field}: values in '{pick}' do not look like {field}")
            else:
                fields[field] = {"column": pick, "by": "model"}
                used.add(pick)
    for field in REQUIRED:
        if field not in fields and field in rules and rules[field] not in used:
            fields[field] = {"column": rules[field], "by": "rules"}
            used.add(rules[field])
    model = answer and {k: answer[k] for k in ("tier", "label", "error")}
    return {"fields": fields, "refused": refused, "model": model}


def score(version_id: str) -> dict:
    version = versions()[version_id]
    per_file, correct, wrong, missing, critical, tokens = {}, 0, 0, 0, [], 0
    for case in labelled():
        columns = {c: [str(x) for x in v] for c, v in case["columns"].items()}
        got = by_rules(version, columns)
        tokens += len(prompt_text(version, columns)) // 4
        right = 0
        for field, truth in case["truth"].items():
            pick = got.get(field)
            if pick == truth:
                right += 1
            elif pick is None:
                missing += 1
            else:
                wrong += 1
                if field in DECIDES_ELIGIBILITY:
                    critical.append(f"{case['name']}: {field} read from '{pick}', should be '{truth}'")
        per_file[case["name"]] = right
        correct += right
    per_decision = tokens / (len(per_file) * len(REQUIRED))
    return {"id": version_id, "note": version["note"], "author": version["author"], "prompt": version["prompt"].strip(),
            "correct": correct, "wrong": wrong, "missing": missing, "total": correct + wrong + missing,
            "per_file": per_file, "critical": critical, "tokens_per_decision": round(per_decision),
            "usd_per_1000_decisions": round(per_decision * USD_PER_MILLION_TOKENS / 1000, 3)}


def gate(candidate: dict, live: dict) -> list[str]:
    """Reasons the candidate may not replace the live version. Empty list means it may."""
    why = [f"wrong on a field that decides eligibility. {c}" for c in candidate["critical"]]
    if candidate["correct"] < live["correct"]:
        why.append(f"{candidate['correct']} fields correct, live version gets {live['correct']}")
    why += [f"worse than live on {name}: {n} vs {live['per_file'][name]}"
            for name, n in candidate["per_file"].items() if n < live["per_file"][name]]
    return why
