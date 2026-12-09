"""Use-case triage. Rules read the words; the model may only raise the risk."""

import re
import textwrap

from readiness_desk.assess import CONTROLS, NEEDS

DATA = ["public", "internal", "investor_personal", "mnpi"]
ACTION = ["read", "draft", "act"]

DATA_RULES = [
    ("mnpi", r"expert network|data room|deal (files|team)|investment committee|non-public|"
             r"confidential|term sheet|position|holdings|trade|order"),
    ("investor_personal", r"\blps?\b|investor|allocator|family member|tax return|passport|kyc|"
                          r"payroll|salar|principal's"),
    ("public", r"\bpublic\b|published|press release|sec filing|10-k"),
]
ACTION_RULES = [
    ("act", r"place orders|execute|(on its own|automatically)|\bwire\b|\bsend (the|a|an|out|every|emails?)\b|\bpay\b|move money|"
            r"approve|delete"),
    ("draft", r"draft|rewrite|writ|summar|digest|answer|posts|memo"),
]
FUNCTION_RULES = [
    ("investor_relations", r"investor relations|ddq|allocator|\blps?\b"),
    ("deals", r"deal|data room|investment committee|term sheet"),
    ("operations", r"operations|reconcil|prime broker|place orders|capital call|wire"),
    ("finance", r"finance|kpi|invoice|tax"),
    ("research", r"analyst|earnings|research|trade idea|commentary|\bpm\b"),
]
HOURS = re.compile(r"(\d+(?:\.\d+)?) hours?")


def first(rules, text: str, default: str) -> str:
    return next((name for name, pat in rules if re.search(pat, text, re.I)), default)


def classify(quote: str) -> dict:
    hours = HOURS.search(quote)
    return {
        "quote": quote,
        "title": textwrap.shorten(quote.rstrip("."), 64, placeholder=" ..."),
        "function": first(FUNCTION_RULES, quote, "other"),
        "data": first(DATA_RULES, quote, "internal"),
        "action": first(ACTION_RULES, quote, "read"),
        "hours": float(hours.group(1)) if hours else None,
    }


def sentences(memo: str) -> list[str]:
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+|\n+", memo) if len(s.strip()) > 15]


def higher(order: list[str], a: str, b) -> str:
    return b if b in order and order.index(b) > order.index(a) else a


def merge(memo: str, reply: dict) -> tuple[list[dict], list[str]]:
    """Rules cover every sentence; model items count only when their quote is in the memo."""
    cases = [classify(s) | {"by": "rules", "notes": []} for s in sentences(memo)]
    rejected = []
    items = reply.get("cases")
    if not isinstance(items, list):
        return cases, ["reply has no cases list"]
    for item in items[:12]:
        n = item.get("n") if isinstance(item, dict) else None
        if type(n) is not int or not 1 <= n <= len(cases):
            rejected.append(f"item for sentence {n!r}: no such sentence in the memo")
            continue
        case = cases[n - 1]
        case["by"] = "model+rules"
        for key, order in (("data", DATA), ("action", ACTION)):
            said = str(item.get(key, "")).strip().lower()
            if (case[key], said) == ("public", "internal"):
                # "public" is only ever read from the request's own words, never defaulted.
                case["notes"].append("model said internal; the request says it is public")
            elif higher(order, case[key], said) != case[key]:
                case["notes"].append(f"model raised {key}: {case[key]} to {said}")
                case[key] = said
                case["model_act"] = case.get("model_act") or said == "act"
            elif said in order and said != case[key]:
                case["notes"].append(f"model said {key} {said}; kept the stricter {case[key]}")
    return cases, rejected


def decide(case: dict, missing: list[str]) -> dict:
    need = [c for c in NEEDS[case["data"]] if c in missing]
    hours = case["hours"]
    if case.get("model_act"):
        lane, why = "ASK_FIRST", ("only the model reads this as software acting on its own: "
                                  "confirm with the requester")
    elif case["action"] == "act":
        lane, why = "NOT_NOW", "it would act on money, orders or records with nobody approving"
    elif need:
        lane, why = "CONTROLS_FIRST", f"{case['data'].replace('_', ' ')} data, controls missing"
    elif case["data"] == "mnpi":
        lane, why = "PILOT_GUARDED", "allowed, with a named reviewer on every output"
    else:
        lane, why = "PILOT_NOW", "controls for this data are in place"
    value = None if hours is None else round(hours * 46 * 0.4)
    return case | {
        "lane": lane,
        "why": why,
        "controls": [CONTROLS[c][1] for c in need],
        "control_ids": need,
        "hours_saved_year": value,
    }


def triage(memo: str, missing: list[str], reply: dict | None = None) -> tuple[list[dict], list[str]]:
    cases, rejected = merge(memo, reply if reply is not None else {"cases": []})
    cases = [decide(c, missing) | {"id": f"U{i}"} for i, c in enumerate(cases, 1)]
    return cases, rejected
