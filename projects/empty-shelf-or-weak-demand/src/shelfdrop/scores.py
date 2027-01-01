"""Counted once, when the image is built: the hidden-day test and the 60 cases, for each choice of normal weeks.

python -m shelfdrop.scores writes scores.json; a click on the page only reads it.
"""

from __future__ import annotations

import json
import random
from datetime import date, timedelta
from pathlib import Path

from . import cases, method, world

OUT = Path(__file__).with_name("scores.json")
TESTS = 200
CANDIDATES = ("counting", "shelf", "promo", "price", "demand")


def _weeks(db) -> list[tuple]:
    """Product-weeks in which every day had stock, late enough to have normal weeks before them."""
    return db.execute("""
        SELECT w, s, sku, date_trunc('week', d + 1)::DATE - 1 AS sunday FROM day
        WHERE d BETWEEN DATE '2026-05-03' AND DATE '2026-10-31' AND sku NOT LIKE 'drops%'
        GROUP BY ALL HAVING count(*) = 7 AND NOT bool_or(short) ORDER BY ALL""").fetchall()


def hidden_day_test(db, choice: str) -> dict:
    """Hide days that did have stock, estimate them as the method would, compare with what really sold.

    "block": 2 to 6 days of a week, estimated from the normal weeks (what an empty shelf needs).
    "week": a whole week, estimated from the level of the other days (what the demand step needs).
    200 tries set the range; 200 others check how often the truth falls inside it.
    """
    rng = random.Random(f"hidden-{choice}")
    method.run(db, choice)  # builds the day table the weeks are picked from
    weeks = _weeks(db)
    out: dict = {}
    for name, column in (("block", "normal"), ("week", "now")):
        periods, hidden = [], []
        for n, (w, s, sku, sunday) in enumerate(rng.sample(weeks, 2 * TESTS)):
            start = sunday - timedelta(21)
            lo, hi = method.windows(choice, start)
            periods.append((f"t{n:03d}", w, s, sku, start, lo, hi))
            offsets = range(7) if name == "week" else rng.sample(range(7), rng.randint(2, 6))
            hidden.extend((f"t{n:03d}", sunday + timedelta(k)) for k in offsets)
        method.run(db, choice, periods, hidden)
        rows = db.execute("""
            SELECT e.period, sum(e.revenue),
                   sum(e.base * e.promo_units * e.price_units * e.paid_price),
                   sum(e.base * e.promo_units * e.price_units * e.paid_price * k.level)
            FROM expected e JOIN demand_level k USING (period, w, s, sku)
            WHERE e.hidden GROUP BY e.period ORDER BY e.period""").fetchall()
        pairs = [(actual, normal if column == "normal" else now) for _, actual, normal, now in rows]
        pairs = [(a, e) for a, e in pairs if a and e]
        half = len(pairs) // 2
        pool = [round(a / e, 4) for a, e in pairs[:half]]
        ordered = sorted(pool)
        low, high = ordered[int(half * 0.05)], ordered[int(half * 0.95)]
        check = pairs[half:]
        out[name] = pool
        out[f"{name}_tries"] = len(check)
        out[f"{name}_error"] = sum(abs(e - a) / a for a, e in check) / len(check)
        out[f"{name}_inside"] = sum(low * e <= a <= high * e for a, e in check) / len(check)
        out[f"{name}_range"] = [low, high]
    return out


def name_cause(result: dict) -> str:
    """The largest drop that is clearly more than chance, or "cannot" when there is none to stand on."""
    steps = {s["key"]: s for s in result["steps"]}
    drop = max(result["before"] - result["after"], 0.03 * result["before"])
    if -steps["cannot"]["usd"] >= 0.4 * drop or any(p["why"] for p in result["parts"]):
        return "cannot"
    clear = [k for k in CANDIDATES if steps[k]["high"] < 0 and -steps[k]["usd"] >= 0.25 * drop]
    if not clear:
        return "cannot"
    best = min(clear, key=lambda k: steps[k]["usd"])
    return "cannot" if abs(steps["rest"]["usd"]) > -steps[best]["usd"] else best


def count_cases(db, choice: str, errors: dict, made: list, lost: dict) -> list[dict]:
    method.run(db, choice)
    results = method.results(db, errors)
    table = []
    for case in made:
        said = name_cause(results[case.id])
        outcome = "cannot" if said == "cannot" else "right" if said == case.cause else "wrong"
        row = {"id": case.id, "story": case.story, "planted": case.cause, "said": said, "outcome": outcome}
        shelf = next(s for s in results[case.id]["steps"] if s["key"] == "shelf")
        if case.cause == "shelf" and said != "cannot":
            row["loss_inside"] = shelf["low"] <= -lost[case.id] <= shelf["high"]
            row["loss_miss"] = abs(-shelf["usd"] - lost[case.id]) / abs(lost[case.id])
        table.append(row)
    return table


def totals(table: list[dict]) -> dict:
    return {
        "cases": len(table),
        "right": sum(r["outcome"] == "right" for r in table),
        "wrong": sum(r["outcome"] == "wrong" for r in table),
        "cannot": sum(r["outcome"] == "cannot" for r in table),
        "cannot_built_in": sum(r["outcome"] == "cannot" and r["planted"] == "cannot" for r in table),
        "shelf_cases": sum(r["planted"] == "shelf" for r in table),
        "shelf_called_demand": sum(r["planted"] == "shelf" and r["said"] == "demand" for r in table),
        "loss_tries": sum("loss_inside" in r for r in table),
        "loss_inside": sum(r.get("loss_inside", False) for r in table),
        "loss_miss": sum(r.get("loss_miss", 0) for r in table) / max(1, sum("loss_miss" in r for r in table)),
    }


def planted_loss(truth: dict) -> float:
    return sum(v["lost_usd"] for (_, _, d), v in truth.items() if isinstance(d, date) and d >= world.NOW)


def count() -> dict:
    rows, truth = world.month()
    month = method.load(rows)
    made = cases.make_cases()
    rows, lost = cases.case_worlds(made)
    all_cases = method.load(rows)
    out = {"month_true_loss": round(planted_loss(truth), 2)}
    for choice in method.CHOICES:
        errors = hidden_day_test(month, choice)
        table = count_cases(all_cases, choice, errors, made, lost)
        out[choice] = {"errors": errors, "table": table, "totals": totals(table)}
    return out


def main() -> None:
    OUT.write_text(json.dumps(count(), separators=(",", ":")))


if __name__ == "__main__":
    main()
