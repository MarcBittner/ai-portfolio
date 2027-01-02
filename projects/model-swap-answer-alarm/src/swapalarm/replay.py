"""One press of the button: replay the saved day, watch the scores, change back, count."""

import difflib
import functools
import json
import math
import statistics
import zlib

from . import detector, store, truth
from .store import DATA, draw

__all__ = ["alarms", "draw", "limit_for", "limits", "run", "scored_ids", "usual_shares"]

KINDS = {"order": "Order status", "returns": "Returns", "setup": "Setup help", "warranty": "Warranty", "billing": "Billing"}
SHARES = {20: 1, 10: 2, 4: 5, 1: 20}  # "1 in N" to the draws out of 20 that are scored
CHANGE = 8 * 3600
DAY = 24 * 3600
PERSON_TAKES = 600  # made up: the person on duty acts ten minutes after the alarm
PRICE = {"old-model": (3.00, 15.00), "new-model": (2.50, 12.00)}  # made-up price per million tokens in, out
SCORER_PRICE = (3.00, 15.00)
ROUTING = """# which model answers each kind of question
order: new-model
returns: new-model
setup: new-model
warranty: new-model
billing: new-model
"""


def usual_shares() -> dict:
    """The wrong share of each kind in two earlier good weeks."""
    history = json.loads((DATA / "history.json").read_text())
    return {kind: (wrong + 0.5) / (n + 1) for kind, (wrong, n) in history.items()}


def limits() -> dict:
    return json.loads((DATA / "limits.json").read_text())


def limit_for(per_20: int) -> float:
    return limits()[str(per_20)]["cusum"]


def scored_ids(db, per_20: int) -> list:
    return [n for (n,) in db.execute("SELECT number FROM served WHERE draw < ? AND wrong IS NOT NULL ORDER BY number", (per_20,))]


def checks(db) -> list:
    return db.execute("SELECT t, sum(moved) FROM checks GROUP BY t ORDER BY t").fetchall()


def alarms(db, per_20: int) -> detector.Seen:
    scored = db.execute("SELECT t, kind, wrong FROM served WHERE draw < ? AND wrong IS NOT NULL ORDER BY t", (per_20,))
    return detector.watch(scored, usual_shares(), limit_for(per_20), checks(db))


def clock(t: int) -> str:
    minutes = (6 * 60 + t // 60) % (24 * 60)
    hour, minute = divmod(minutes, 60)
    return f"{(hour - 1) % 12 + 1}{f':{minute:02d}' if minute else ''} {'AM' if hour < 12 else 'PM'}"


def upper_share(wrong: int, n: int) -> float:
    """The highest wrong share that would still give this few wrong answers 1 time in 20 (exact binomial)."""
    if wrong >= n:
        return 1.0
    low, high = 0.0, 1.0
    for _ in range(40):
        p = (low + high) / 2
        tail = sum(math.comb(n, k) * p**k * (1 - p) ** (n - k) for k in range(wrong + 1))
        low, high = (p, high) if tail > 0.05 else (low, p)
    return high


def cost(price, tokens_in, tokens_out) -> float:
    return (tokens_in * price[0] + tokens_out * price[1]) / 1e6


def monitor(db, model: str) -> dict:
    rows = db.execute("SELECT t, seconds, error, finish, tokens_in, tokens_out FROM served WHERE model = ?", (model,)).fetchall()
    hours = {t // 3600 for t, *_ in rows}
    up = {t // 3600 for t, _, error, *_ in rows if error is None}
    answered = [r for r in rows if r[2] is None]
    return {
        "requests": len(rows),
        "hours": len(hours),
        "hours_up": len(up),
        "seconds": round(statistics.median(r[1] for r in answered), 2),
        "errors": round(100 * (len(rows) - len(answered)) / len(rows), 2),
        "cost_per_100": round(100 * sum(cost(PRICE[model], r[4], r[5]) for r in answered) / len(answered), 2),
        "cut_off": sum(r[3] == "length" for r in answered),
    }


def changed_lines(kinds: list) -> str:
    after = ROUTING
    for kind in kinds:
        after = after.replace(f"{kind}: new-model", f"{kind}: old-model")
    diff = difflib.unified_diff(ROUTING.splitlines(), after.splitlines(), lineterm="", n=0)
    return "\n".join(line for line in diff if line[:1] in "+-" and line[:3] not in ("+++", "---"))


def run(db, per_20: int) -> dict:
    seen = alarms(db, per_20)
    other, real = answer_key(db)
    usual = usual_shares()
    limit = limit_for(per_20)
    back = {kind: t + PERSON_TAKES for kind, t in seen.alarms.items()}

    served = []  # the day as the customers got it: after the change back, the old model's calls
    query = "SELECT number, t, kind, wrong, score_missing, score_in, score_out, error FROM served WHERE draw < ? ORDER BY t"
    for number, t, kind, wrong, missing, score_in, score_out, error in db.execute(query, (per_20,)):
        if kind in back and t >= back[kind]:
            call = other[number]
            wrong, missing, score_in, score_out, error = (
                call[c] for c in ("wrong", "score_missing", "score_in", "score_out", "error"))
        served.append((number, t, kind, wrong, missing, score_in, score_out, error))

    kinds = []
    for kind, name in KINDS.items():
        end = back.get(kind, DAY)
        parts = {}
        for key, low, high in (("before", 0, CHANGE), ("after", CHANGE, end)):
            verdicts = [r[3] for r in served if r[2] == kind and low <= r[1] < high and r[3] is not None]
            parts[key] = {"scored": len(verdicts), "right": len(verdicts) - sum(verdicts)}
        n, wrong = parts["after"]["scored"], parts["after"]["scored"] - parts["after"]["right"]
        hidden = max(0.0, upper_share(wrong, n) - usual[kind])
        if kind in seen.alarms:
            word, hidden_points = "Worse", None
        else:
            word = "Too few scores to tell" if hidden > detector.SHIFT else "No drop seen"
            hidden_points = round(100 * hidden)
        kinds.append({"kind": kind, "name": name, "word": word, "hidden": hidden_points, **parts})

    customers, hurt = [], dict.fromkeys(KINDS, 0)
    for number, t, kind, error in db.execute("SELECT number, t, kind, error FROM served WHERE t >= ? ORDER BY t", (CHANGE,)):
        if t < back.get(kind, DAY) and error is None and number in real["new"] and number not in real["old"]:
            customers.append(t)
            hurt[kind] += 1
    worst = max(hurt, key=hurt.get)  # what really happened, known only because the day is made up

    answers = sum(cost(SCORER_PRICE, r[5], r[6]) for r in served if r[5] is not None)
    check = sum(cost(SCORER_PRICE, i, o) for i, o in db.execute("SELECT score_in, score_out FROM checks"))

    series = {}
    for kind in KINDS:
        points = [(t, value) for t, value in seen.series[kind]]
        if kind in back:
            later = [(r[1], r[2], r[3]) for r in served if r[2] == kind and r[1] >= back[kind] and r[3] is not None]
            points.append((back[kind], None))
            points += detector.watch(later, usual, float("inf")).series[kind]
        thinned = {}
        for t, value in points:
            slot = t // 600
            if value is None:
                thinned[(slot, "gap")] = [round(t / 3600, 3), None]
                continue
            y = round(value / limit, 3)
            if (slot, "v") not in thinned or y > thinned[(slot, "v")][1]:
                thinned[(slot, "v")] = [round(t / 3600, 3), y]
        series[kind] = sorted(thinned.values())

    first = min(seen.alarms, key=seen.alarms.get) if seen.alarms else None
    return {
        "share": next(n for n, p in SHARES.items() if p == per_20),
        "alarm": first and {"kind": first, "name": KINDS[first], "t": seen.alarms[first], "clock": clock(seen.alarms[first])},
        "also": [KINDS[k] for k in seen.alarms if k != first],
        "changed_back_at": first and back[first],
        "changed_back_clock": first and clock(back[first]),
        "change_clock": clock(CHANGE),
        "scorer_changed_at": seen.scorer_changed_at,
        "scored": sum(r[3] is not None for r in served),
        "missing": sum(r[4] for r in served),
        "customers": len(customers),
        "worse_kind": {"kind": worst, "name": KINDS[worst]},
        "customer_times": customers,
        "kinds": kinds,
        "monitor": {"before": monitor(db, "old-model"), "after": monitor(db, "new-model")},
        "cost": {"answers": round(answers, 2), "check": round(check, 2), "day": round(answers + check, 2)},
        "series": series,
        "settings": changed_lines([first]) if first else "",
        "example": example(db, per_20, first, back, other, real),
    }


@functools.lru_cache(maxsize=2)
def answer_key(db):
    """The other model's calls and the truth. Read only after the alarm has been raised."""
    return store.load_other_model(db), truth.load()


def example(db, per_20, kind, back, other, real):
    """The first scored answer of the worse kind that the old model would have got right."""
    if kind is None:
        return None
    query = ("SELECT number, t, question, paper_title, paper, answer, model, tokens_in, tokens_out, seconds, why FROM served "
             "WHERE kind = ? AND draw < ? AND wrong = 1 AND t >= ? AND t < ? ORDER BY t")
    for row in db.execute(query, (kind, per_20, CHANGE, back[kind])):
        number, t, question, title, paper, answer, model, tokens_in, tokens_out, seconds, why = row
        if number in real["new"] and number not in real["old"]:
            old = other[number]
            return {
                "number": number, "clock": clock(t), "question": question, "paper_title": title, "paper": paper,
                "model": model, "tokens_in": tokens_in, "tokens_out": tokens_out, "seconds": round(seconds, 1),
                "cost": round(cost(PRICE[model], tokens_in, tokens_out), 4), "answer": answer, "verdict": "Wrong", "why": why,
                "old_answer": old["answer"], "old_verdict": "Right" if old["wrong"] == 0 else
                "Wrong" if old["wrong"] else "Not scored",
            }
    return None


def trace_json(db, number: int) -> bytes | None:
    row = db.execute("SELECT line FROM raw WHERE number = ?", (number,)).fetchone()
    return row and zlib.decompress(row[0])
