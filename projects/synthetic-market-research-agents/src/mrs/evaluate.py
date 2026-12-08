"""Offline, reproducible eval: coder accuracy per class on a hand-labelled set, and a drift check."""

import json
import sys

from .coding import code_answer
from .report import verify

LABELLED = [
    ("price", "It is just too much money for what it is."), ("price", "I would only do it if it were cheap."),
    ("price", "My budget is tight, I cannot afford another subscription."),
    ("price", "Feels pricey next to cooking from scratch."), ("price", "Cost per meal is the whole story."),
    ("price", "I want to know it is worth the money first."),
    ("convenience", "I am busy and need something quick."), ("convenience", "Saves me the shopping trip."),
    ("convenience", "No planning is the selling point."), ("convenience", "Anything that cuts the effort of dinner."),
    ("convenience", "I would pay to save time on weeknights."), ("convenience", "Quick meals after a long shift."),
    ("quality", "The ingredients have to be fresh."), ("quality", "If it tastes average I am out."),
    ("quality", "Quality of the produce decides it for me."), ("quality", "Nothing worse than spoiled veg in the box."),
    ("quality", "Good taste or no deal."), ("quality", "I care about where the ingredients come from."),
    ("variety", "I need new recipes or I get bored."), ("variety", "The same meals every week would kill it."),
    ("variety", "A real choice of dishes matters."), ("variety", "Variety is why I would try it."),
    ("variety", "I would repeat the same three dishes, so no."), ("variety", "Boring menus are a deal breaker."),
    ("health", "I watch calories and need the nutrition shown."), ("health", "Allergies mean I have to see everything."),
    ("health", "Portion size matters for my diet."), ("health", "It must be healthy first."),
    ("health", "My diet rules out most kits."), ("health", "I need the nutrition facts per portion."),
    ("flexibility", "I want to cancel any time."), ("flexibility", "Skip a week without a fee, please."),
    ("flexibility", "No contract, no lock-in."), ("flexibility", "Pause when I travel."),
    ("flexibility", "I will not commit for a year."), ("flexibility", "Cancel in one click or I am gone."),
    (None, "Hard to say really."), (None, "My partner decides these things."),
    (None, "It depends on the week."), (None, "Not sure what would tip it."),
    ("convenience", "Dinner is a grind, I just want it handled."),
    ("price", "Honestly depends what the bill looks like at the end."),
]
MIN_ACC = 0.9


def coder_eval() -> dict:
    per: dict[str, list[int]] = {}
    wrong = []
    for label, text in LABELLED:
        got = code_answer(text)["theme"]
        ok = got == label
        per.setdefault(str(label), []).append(int(ok))
        if not ok:
            wrong.append({"text": text, "expected": label, "got": got})
    rows = [{"label": k, "n": len(v), "accuracy": round(sum(v) / len(v), 3)} for k, v in per.items()]
    total = sum(sum(v) for v in per.values()) / len(LABELLED)
    return {"per_class": rows, "overall": round(total, 3), "wrong": wrong, "gate": MIN_ACC,
            "pass": total >= MIN_ACC}


def drift_eval() -> dict:
    facts = {"n": 12, "mean_intent": 3.4, "top2_pct": 50.0, "top_theme": "price", "top_theme_pct": 33.3,
             "price": 14, "adoption_pct": 11.8, "adoption_lo": 9.1, "adoption_hi": 14.2, "best_price": 12,
             "uncoded": 0}
    ids = {f"R{i:02d}" for i in range(1, 13)}
    cases = [
        ("Mean intent is 3.4 out of 5 [R03].", True), ("Fifty percent rate it 4 or 5, that is 50.0%.", True),
        ("Adoption is 11.8% at $14.", True), ("Revenue peaks at $12.", True),
        ("Mean intent is 4.1 out of 5.", False), ("Adoption is 31% at $14.", False),
        ("Respondent [R44] loved it.", False), ("Revenue peaks at $18.", False),
        ("The band is 2.0% to 40.0%.", False), ("[R05] and [R98] agree.", False),
    ]
    rows = []
    for text, should_pass in cases:
        passed = not verify(text, facts, ids)["removed"]
        rows.append({"text": text, "expected_pass": should_pass, "verifier_pass": passed,
                     "correct": passed == should_pass})
    return {"cases": rows, "accuracy": round(sum(r["correct"] for r in rows) / len(rows), 3)}


def full() -> dict:
    return {"coder": coder_eval(), "drift": drift_eval()}


if __name__ == "__main__":
    out = full()
    print(json.dumps(out, indent=1))
    sys.exit(0 if out["coder"]["pass"] and out["drift"]["accuracy"] == 1.0 else 1)
