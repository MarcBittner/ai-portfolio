"""Question -> plan. Rules here; the model's plan (agent.py) must pass the same validation."""

import re
from datetime import date

from btlake import data

OPS = ("close", "return", "rank", "universe")
MONTHS = {m: i for i, m in enumerate(
    ["january", "february", "march", "april", "may", "june", "july", "august", "september", "october",
     "november", "december"], 1)}
ISO = re.compile(r"\b(\d{4}-\d{2}-\d{2})\b")
MD = re.compile(r"\b(?:(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.? (\d{1,2})|"
                r"(\d{1,2}) (jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*)\b", re.IGNORECASE)
KNOW = re.compile(r"\b(knew|known|know|knowing|at the time|then)\b", re.IGNORECASE)
STOP = {"WHAT", "WAS", "THE", "CLOSE", "RETURN", "FROM", "SHOW", "WHICH", "RANK", "ON", "AS", "WE", "IT",
        "ALL", "AND", "ONLY", "USING", "DAY", "KNEW", "KNOWN", "NOW", "IN", "OF", "FOR", "WERE", "LISTED",
        "SECURITIES", "BY", "TO", "A", "IS", "PRICE", "DID", "HAVE", "WHEN", "THEN", "THEY", "TODAY"}


def question_dates(q: str) -> list[tuple[int, str]]:
    found = [(m.start(), m.group(1)) for m in ISO.finditer(q)]
    for m in MD.finditer(q):
        mon = (m.group(1) or m.group(4))[:3].lower()
        day = int(m.group(2) or m.group(3))
        num = next(i for k, i in MONTHS.items() if k.startswith(mon))
        try:
            found.append((m.start(), date(2024, num, day).isoformat()))
        except ValueError:
            continue
    return sorted(found)


def in_coverage(d: str) -> bool:
    try:
        return data.START <= date.fromisoformat(d) <= data.END
    except ValueError:
        return False


def candidate_idents(q: str) -> list[str]:
    return [w for w in re.findall(r"\b[A-Za-z][A-Za-z0-9]{2,11}\b", q) if w.upper() not in STOP and
            not re.fullmatch(r"(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*", w, re.IGNORECASE)
            and not w.isdigit()]


def rule_plan(q: str, lake) -> dict:
    low = q.lower()
    dates = question_dates(q)
    know_pos = KNOW.search(q)
    known = None
    valid = [d for _, d in dates]
    if know_pos:
        after = [(p, d) for p, d in dates if p > know_pos.start()]
        if after:
            known = after[0][1]
            valid = [d for p, d in dates if (p, d) != after[0]]
    if "rank" in low or "ranking" in low:
        op = "rank"
    elif "listed" in low or "universe" in low:
        op = "universe"
    elif "return" in low:
        op = "return"
    else:
        op = "close"
    plan: dict = {"op": op, "known_asof": known}
    if op == "rank":
        m = re.search(r"(\d+)[- ]day", low)
        plan["lookback"] = int(m.group(1)) if m else 2
        plan["date"] = valid[0] if valid else None
        if known is None and re.search(r"only (what|data)|using only|point.in.time", low) and plan["date"]:
            plan["known_asof"] = plan["date"]
    elif op == "universe":
        plan["date"] = valid[0] if valid else None
    elif op == "return":
        plan["start"], plan["end"] = (valid + [None, None])[:2]
    else:
        plan["date"] = valid[0] if valid else None
    if op in ("close", "return"):
        for w in candidate_idents(q):
            if lake.resolve(w):
                plan["security"] = w
                break
        else:
            ids = candidate_idents(q)
            plan["security"] = ids[0] if ids else None
    return plan


def validate(plan, q: str, lake) -> tuple[dict | None, str]:
    """Return (clean plan, '') or (None, reason). Dates must come from the question text."""
    if not isinstance(plan, dict) or plan.get("op") not in OPS:
        return None, "unknown operation"
    grounded = {d for _, d in question_dates(q)}
    out: dict = {"op": plan["op"], "known_asof": None}
    for k in ("date", "start", "end", "known_asof"):
        v = plan.get(k)
        if v in (None, "", "null"):
            continue
        if not isinstance(v, str) or not in_coverage(v):
            return None, f"{k} {v!r} is outside the lake coverage {data.START}..{data.END}"
        if v not in grounded:
            return None, f"{k} {v} does not appear in the question"
        out[k] = v
    need = {"close": ("date",), "return": ("start", "end"), "rank": ("date",), "universe": ("date",)}[plan["op"]]
    for k in need:
        if k not in out:
            return None, f"missing {k}"
    if plan["op"] in ("close", "return"):
        sec = str(plan.get("security") or "")
        if not sec:
            return None, "missing security"
        out["security"] = sec
    if plan["op"] == "rank":
        lb = plan.get("lookback", 2)
        out["lookback"] = lb if isinstance(lb, int) and 1 <= lb <= 10 else 2
    if KNOW.search(q) and out["known_asof"] is None and (plan.get("known_asof") in (None, "")):
        return None, "question asks what was known then but the plan has no knowledge time"
    return out, ""
