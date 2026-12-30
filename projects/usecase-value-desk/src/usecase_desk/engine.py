import math
import random
import re
import sqlite3
from functools import cache

from .cases import BRIEFS, CASES, FIELDS

RANK_SQL = """SELECT id, decision, owner,
  ROUND(per_year * bad_rate * cost_bad * saved) AS at_stake,
  MIN(months / 24.0, 1.0)
    * CASE labels WHEN 'ready' THEN 1.0 WHEN 'partial' THEN 0.6 ELSE 0.1 END
    * CASE WHEN access_days <= 30 THEN 1.0 WHEN access_days <= 60 THEN 0.7 ELSE 0.4 END
    * CASE WHEN lead_days >= 2 THEN 1.0 ELSE 0.5 END AS feasibility
FROM use_case
ORDER BY at_stake * feasibility DESC"""

HOLDOUT = 4000
# How well each score separates bad cases from good ones in the invented holdout.
SIGNAL = {"rule": 0.8, "model": 1.7, "leaky": 3.6}


def rank() -> list[dict]:
    db = sqlite3.connect(":memory:")
    db.row_factory = sqlite3.Row
    db.execute(f"CREATE TABLE use_case ({', '.join(FIELDS)})")
    db.executemany(f"INSERT INTO use_case VALUES ({', '.join('?' * len(FIELDS))})",
                   [tuple(c[f] for f in FIELDS) for c in CASES.values()])
    rows = [dict(r) for r in db.execute(RANK_SQL)]
    db.close()
    for r in rows:
        r["score"] = round(r["at_stake"] * r["feasibility"])
        r["feasibility"] = round(r["feasibility"], 2)
        r["can_start"] = r["feasibility"] >= 0.5
        r["labels"] = CASES[r["id"]]["labels"]
        r["months"] = CASES[r["id"]]["months"]
    return rows


@cache
def holdout(case_id: str) -> tuple:
    """(is_bad, rule score, model score, leaky score) per case, the same on every run."""
    case, rng = CASES[case_id], random.Random(f"holdout:{case_id}")
    out = []
    for _ in range(HOLDOUT):
        bad = rng.random() < case["bad_rate"]
        noise = rng.gauss(0, 1)
        out.append((bad, *(SIGNAL[k] * bad + 0.8 * noise + 0.6 * rng.gauss(0, 1)
                           for k in ("rule", "model", "leaky"))))
    return tuple(out)


def _side(case: dict, rows: tuple, column: int, share: float) -> dict:
    acted = max(1, math.floor(len(rows) * share))
    top = sorted(rows, key=lambda r: r[column], reverse=True)[:acted]
    caught = sum(r[0] for r in top)
    bad = sum(r[0] for r in rows)
    scale = case["per_year"] / len(rows)
    value = (caught * case["saved"] * case["cost_bad"] - acted * case["cost_act"]) * scale
    return {"acted": acted, "caught": caught, "false_alarms": acted - caught,
            "precision": round(caught / acted, 3), "recall": round(caught / bad, 3) if bad else 0,
            "value_year": round(value)}


def backtest(case_id: str, share: float, leaky: bool = False) -> dict:
    case, rows = CASES[case_id], holdout(case_id)
    rule = _side(case, rows, 1, share)
    model = _side(case, rows, 3 if leaky else 2, share)
    return {"case": case_id, "share": share, "leaky": leaky, "cases": len(rows),
            "bad": sum(r[0] for r in rows), "rule": rule, "model": model,
            "lift_year": model["value_year"] - rule["value_year"]}


TEAMWORDS = re.compile(r"\b(team|department|dept|everyone|tbd|business|company)\b", re.I)
WINDOW = re.compile(r"\bwithin\s+\d+\s*(hour|day|week|month)s?\b", re.I)
LABELS = {"question": "Business question", "target": "Prediction target", "sources": "Data sources",
          "baseline": "Baseline", "kpi": "Success KPI", "owner": "Owner on the customer side"}


def check_brief(case_id: str, brief: dict, share: float, leaky: bool) -> dict:
    case = CASES[case_id]
    result = None if case["labels"] == "none" else backtest(case_id, share, leaky)
    text = {k: str(brief.get(k, "")).strip() for k in LABELS}
    problems = [f"{LABELS[k]}: empty." for k, v in text.items() if not v]
    if text["target"] and not WINDOW.search(text["target"]):
        problems.append("Prediction target: say how far ahead, for example 'within 2 days'.")
    if text["owner"] and TEAMWORDS.search(text["owner"]):
        problems.append("Owner on the customer side: name one role that can be asked, not a group.")
    if text["kpi"] and not re.search(r"\d", text["kpi"]):
        problems.append("Success KPI: it has no number, so nobody can sign it off after.")
    if case["labels"] == "none":
        problems.append("Data: no past outcomes are recorded, so there is nothing to learn from.")
    if leaky:
        problems.append("Backtest: it uses a column written after the decision. Turn it off.")
    if result and result["lift_year"] <= 0:
        problems.append("Value: the model is not worth more than the current rule here.")
    signed = not problems
    page = None
    if signed:
        m, r = result["model"], result["rule"]
        page = "\n".join(
            [f"{LABELS[k]}: {text[k]}" for k in LABELS]
            + ["",
               f"For finance: acting on the top {share:.0%} of cases, the model finds "
               f"{m['caught']} of {result['bad']} bad ones in the holdout; the current rule finds "
               f"{r['caught']}. At the stated costs that is ${result['lift_year']:,} a year more "
               f"than today. It is a forecast from past data, to be measured after launch."])
    return {"signed": signed, "problems": problems, "page": page,
            "promise_year": result["lift_year"] if signed else None, "backtest": result}


def after_launch(case_id: str, share: float, used: float, held: float) -> dict:
    """used: share of flagged cases people act on; held: share of the backtest's edge still seen live."""
    case, result = CASES[case_id], backtest(case_id, share)
    rule, model = result["rule"], result["model"]
    scale = case["per_year"] / result["cases"]
    caught = rule["caught"] + (model["caught"] - rule["caught"]) * held
    value = (caught * case["saved"] * case["cost_bad"] - model["acted"] * case["cost_act"]) * scale
    delivered = round(value * used - rule["value_year"])
    promise = result["lift_year"]
    ratio = delivered / promise if promise > 0 else 0.0
    if ratio >= 0.8:
        verdict, todo = "Delivered", "Sign it off with the sponsor and propose the next use case."
    elif used < held:
        verdict, todo = "Adoption problem", (
            "The flags are not acted on. Sit with the users, find what blocks them and put the "
            "flag inside the screen they already use.")
    else:
        verdict, todo = "Model problem", (
            "The live edge is well under the backtest. Take it to the engineer: check what "
            "changed in the data before asking users for more.")
    following = next((r for r in rank() if r["id"] != case_id and r["can_start"]), None)
    return {"promise_year": promise, "delivered_year": delivered, "ratio": round(ratio, 2),
            "verdict": verdict, "todo": todo, "next": following}


def example_brief(case_id: str) -> dict:
    blank = dict.fromkeys(LABELS, "")
    return blank | BRIEFS.get(case_id, {"owner": CASES[case_id]["owner"]})
