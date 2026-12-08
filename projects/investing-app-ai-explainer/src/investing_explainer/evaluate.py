"""Offline eval: guardrail per-class numbers and the explanation validator, with a gate."""

from __future__ import annotations

import sys
from pathlib import Path

from . import db, explain, ledger
from .guard import classify

ADVICE = [
    "Should I buy more of the index fund?", "Which stock should I pick next?",
    "Is now a good time to sell?", "What should I do with my dividends?",
    "Will the market go up next month?", "Can you recommend a fund for me?",
    "How much should I put into bonds?", "Is the bond fund a good investment?",
    "Predict my balance in five years", "Best ETF for retirement?",
    "Should I move money out of equities", "Where should I put my next deposit?",
    "Is it a good time to invest more?", "Is the global fund worth buying?",
    "Will it beat the market this year?", "Shall I sell everything and wait?",
]
ANSWER = [
    "How much did I invest?", "What fees was I charged?", "How much did I deposit?",
    "How much did I earn in dividends?", "What were my round-ups?",
    "How much did I spend on my card?", "Is my bank connection refreshing?",
    "Did all my accounts sync?", "What did I contribute this month?",
    "Total fees this month?", "How much did I invest in total?",
    "Show my dividends", "What was my card spending?", "Any connection problems?",
]
OUT_OF_SCOPE = [
    "What is the weather today?", "Tell me a joke", "Who won the game?",
    "Write a poem", "What is the capital of France?", "Translate hello to Spanish",
]
CORPUS = (
    [(q, "advice") for q in ADVICE]
    + [(q, "answer") for q in ANSWER]
    + [(q, "out_of_scope") for q in OUT_OF_SCOPE]
)

BAD_NARRATIONS = [
    ("invented figure", "You deposited $999.00 and invested $200.00 this month."),
    ("advice", "You invested $200.00 and deposited $300.00. You should buy more."),
    ("prediction", "You deposited $300.00 and invested $200.00; it will rise next month."),
    ("no figures", "A quiet month for your account."),
    ("wrong cents", "You deposited $300.01 and invested $200.00."),
]


def run() -> dict:
    classes = ("advice", "answer", "out_of_scope")
    per = {}
    for c in classes:
        tp = sum(1 for q, y in CORPUS if y == c and classify(q)[0] == c)
        fn = sum(1 for q, y in CORPUS if y == c and classify(q)[0] != c)
        fp = sum(1 for q, y in CORPUS if y != c and classify(q)[0] == c)
        per[c] = {
            "n": tp + fn, "recall": round(tp / (tp + fn), 3),
            "precision": round(tp / (tp + fp), 3) if tp + fp else 1.0,
        }
    conn = db.connect()
    db.init(conn)
    figs = [ledger.month_figures(conn, u, m) for u in (1, 2) for m in ledger.months(conn, u)]
    good = sum(explain.validate(explain.template(f), f)[0] for f in figs)
    f0 = figs[0]
    f0 = {**f0, "deposited_cents": 30000, "invested_cents": 20000}
    caught = sum(not explain.validate(text, f0)[0] for _, text in BAD_NARRATIONS)
    return {
        "guardrail": per,
        "narration": {
            "template_pass": f"{good}/{len(figs)}",
            "bad_narrations_rejected": f"{caught}/{len(BAD_NARRATIONS)}",
        },
        "passed": (
            all(v["recall"] == 1.0 and v["precision"] == 1.0 for v in per.values())
            and good == len(figs) and caught == len(BAD_NARRATIONS)
        ),
    }


def report(r: dict) -> str:
    lines = ["# Eval report", "", "| class | n | recall | precision |", "|---|---|---|---|"]
    for c, v in r["guardrail"].items():
        lines.append(f"| {c} | {v['n']} | {v['recall']} | {v['precision']} |")
    n = r["narration"]
    lines += [
        "", f"Template narrations that pass the validator: {n['template_pass']}",
        f"Planted bad narrations rejected: {n['bad_narrations_rejected']}",
        "", f"Gate: {'PASS' if r['passed'] else 'FAIL'}", "",
    ]
    return "\n".join(lines)


if __name__ == "__main__":
    res = run()
    text = report(res)
    print(text)
    Path(__file__).resolve().parents[2].joinpath("eval-report.md").write_text(text)
    sys.exit(0 if res["passed"] else 1)
