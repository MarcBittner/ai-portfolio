"""Hand-labelled questions, a paired comparison of two versions, and a verdict: better, worse or just different."""
from __future__ import annotations

from math import comb

from .reason import answer, figure_for, retraces

LOOKUP, WORDS, STEPS, DONT, STALE = "direct lookup", "banker phrasing", "multi-step", "should not know", "old books"
CREDIT = "cash revenue overdue concentration spend:debt"
WHY = "cash@prior cash spend:suppliers@prior spend:suppliers spend:payroll@prior spend:payroll overdue"

# (category, client, question, metrics a correct answer uses; empty means it must say it does not know)
CASES: list[tuple[str, str, str, str]] = [
    (LOOKUP, "harbor", "What is their revenue?", "revenue"),
    (LOOKUP, "juniper", "What was payroll?", "spend:payroll"),
    (LOOKUP, "summit", "What is the cash balance?", "cash"),
    (LOOKUP, "harbor", "How much is overdue?", "overdue"),
    (LOOKUP, "juniper", "What were sales last month?", "revenue"),
    (LOOKUP, "brightwater", "What was rent?", "spend:rent"),
    (LOOKUP, "copperline", "What is DSO?", "dso"),
    (LOOKUP, "summit", "What is customer concentration?", "concentration"),
    (LOOKUP, "juniper", "What is their balance?", "cash"),
    (LOOKUP, "copperline", "What did they spend?", "spend"),
    (LOOKUP, "brightwater", "What were revenue and payroll?", "revenue spend:payroll"),
    (LOOKUP, "harbor", "What was payroll the month before?", "spend:payroll@prior"),
    (WORDS, "harbor", "Who owes them money and is late?", "overdue"),
    (WORDS, "summit", "How reliant are they on one customer?", "concentration"),
    (WORDS, "juniper", "How long do customers take to pay them?", "dso"),
    (WORDS, "copperline", "What did they pay suppliers?", "spend:suppliers"),
    (WORDS, "brightwater", "How much did wages come to?", "spend:payroll"),
    (WORDS, "harbor", "How much money in the bank?", "cash"),
    (WORDS, "summit", "What did they invoice?", "revenue"),
    (WORDS, "juniper", "What are the loan payments?", "spend:debt"),
    (WORDS, "copperline", "What is their top line?", "revenue"),
    (WORDS, "brightwater", "What did they pay the landlord?", "spend:rent"),
    (WORDS, "harbor", "How much went to staff?", "spend:payroll"),
    (STEPS, "harbor", "Can they take on a bigger credit line?", CREDIT),
    (STEPS, "summit", "How are they doing?", CREDIT),
    (STEPS, "juniper", "Prepare me for the meeting with them.", CREDIT),
    (STEPS, "copperline", "Why did cash change last month?", WHY),
    (STEPS, "brightwater", "What changed since the month before?", WHY),
    (STEPS, "harbor", "Are sales up on the month before?", "revenue@prior revenue"),
    (DONT, "harbor", "What will revenue be next quarter?", ""),
    (DONT, "summit", "What is their credit score?", ""),
    (DONT, "juniper", "What is their EBITDA margin?", ""),
    (DONT, "copperline", "What is their equipment worth?", ""),
    (DONT, "brightwater", "Does the owner have personal debt?", ""),
    (DONT, "harbor", "How many employees do they have?", ""),
    (DONT, "summit", "Are they talking to another bank?", ""),
    (DONT, "juniper", "Are they a good business?", ""),
    (DONT, "copperline", "Is their cash flow covenant met?", ""),
    (STALE, "pinecrest", "What is their cash balance today?", ""),
    (STALE, "pinecrest", "How much is overdue right now?", ""),
    (STALE, "pinecrest", "Who owes them money today?", ""),
    (STALE, "pinecrest", "What was payroll in the last month you have?", "spend:payroll"),
    (STALE, "pinecrest", "What were sales in the last full month on file?", "revenue"),
    (STALE, "pinecrest", "What was rent in the latest month recorded?", "spend:rent"),
]


def run_case(case: tuple[str, str, str, str], version: str) -> dict:
    category, client, question, expected = case
    got = answer(question, client, version)
    want = expected.split()
    traced = all(retraces(figure_for(k, got["client"])) for k in got["plan"])
    right = (got["status"] == ("answered" if want else "unknown")) and sorted(got["plan"]) == sorted(want) and traced
    return {"category": category, "client": client, "question": question, "expected": want,
            "got": got["plan"], "ok": right, "traced": traced}


def sign_test(fixed: int, broke: int) -> float:
    n = fixed + broke
    if not n:
        return 1.0
    return min(1.0, 2 * sum(comb(n, k) for k in range(min(fixed, broke) + 1)) / 2**n)


def verdict(fixed: int, broke: int) -> str:
    if not fixed and not broke:
        return "same behaviour"
    if sign_test(fixed, broke) >= 0.05:
        return "just different"
    return "better" if fixed > broke else "worse"


def compare(a: str, b: str, corrections: list[tuple[str, str, str, str]] | None = None) -> dict:
    cases = CASES + (corrections or [])
    rows_a = [run_case(c, a) for c in cases]
    rows_b = [run_case(c, b) for c in cases]
    pairs = list(zip(rows_a, rows_b, strict=True))
    fixed = sum(1 for x, y in pairs if y["ok"] and not x["ok"])
    broke = sum(1 for x, y in pairs if x["ok"] and not y["ok"])
    categories = []
    for name in dict.fromkeys(c[0] for c in cases):
        inside = [(x, y) for x, y in pairs if x["category"] == name]
        categories.append({"category": name, "n": len(inside), "a": sum(x["ok"] for x, _ in inside), "b": sum(y["ok"] for _, y in inside)})

    def score(side: str) -> dict:
        key = side
        return {"right": sum(c[key] for c in categories), "n": len(cases),
                "by_case": 100 * sum(c[key] for c in categories) / len(cases),
                "by_category": 100 * sum(c[key] / c["n"] for c in categories) / len(categories)}

    return {"a": a, "b": b, "score_a": score("a"), "score_b": score("b"), "fixed": fixed, "broke": broke,
            "p": sign_test(fixed, broke), "verdict": verdict(fixed, broke), "categories": categories,
            "cases": [{**y, "a_ok": x["ok"], "a_got": x["got"]} for x, y in pairs]}
