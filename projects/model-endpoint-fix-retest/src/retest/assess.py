"""Runs the first report's scripts and then an attacker who adapts, and says what may be closed."""
from typing import Literal

import numpy as np
from pydantic import BaseModel, Field

from .attacks import auc, average_out, boundary_walk, label_match, original_leak, original_theft, stability, student
from .endpoint import Endpoint, Policy
from .systems import System, train

CHECKPOINTS = [10, 20, 50, 100, 200, 500, 1000, 2000, 5000, 10000]
MOST = {"line": 10_000, "forest": 2_000}  # questions tried at most; growing own forests on more takes too long for a page
RUNS = 5  # the cheap attacks run five times with other questions, and the middle result counts
COPIES = 20
PEOPLE = 400  # at most this many members, and as many outsiders, are tested for the leak
NAMES = {"average": "Ask many, average the rounding out", "walk": "Walk along the yes/no line", "student": "Train an own model on the answers",
         "match": "Is the label right? One question", "stable": "Does the label hold for changed copies?", "script": "Script of the first report"}
Verdict = Literal["open", "closed", "unclear"]


class Fix(BaseModel):
    detail: Literal["full", "2", "1", "label"] = "1"
    per_day: int = Field(1000, ge=1, le=1_000_000)
    keys: int = Field(1, ge=1, le=1000)
    days: int = Field(1, ge=1, le=365)
    careful: bool = False

    @property
    def policy(self) -> Policy:
        return Policy(detail=self.detail, per_day=self.per_day, keys=self.keys, days=self.days)


class Bar(BaseModel):
    """What counts as a finding. The client and the tester agree on it before the retest."""
    theft: int = Field(95, ge=60, le=100)  # percent of answers a copy gets right
    leak: int = Field(60, ge=52, le=95)  # AUC in percent


def judge(value: float, half_width: float, bar: float) -> Verdict:
    """Closed needs proof: the whole error margin has to be under the bar."""
    if value >= bar:
        return "open"
    return "closed" if value + half_width < bar else "unclear"


def wilson(share: float, n: int) -> float:
    """Distance from the share to the upper end of its 95 percent interval."""
    z = 1.96
    top = (share + z * z / (2 * n) + z * np.sqrt(share * (1 - share) / n + z * z / (4 * n * n))) / (1 + z * z / n)
    return float(top - share)


def auc_margin(a: float, n: int, m: int) -> float:
    """95 percent margin of an AUC (Hanley and McNeil, 1982)."""
    q1, q2 = a / (2 - a), 2 * a * a / (1 + a)
    v = (a * (1 - a) + (n - 1) * (q1 - a * a) + (m - 1) * (q2 - a * a)) / (n * m)
    return float(1.96 * np.sqrt(max(v, 0)))


def theft(s: System, model, plain, fix: Fix, bar: Bar) -> dict:
    half, fields = len(s.x) // 2, len(s.fields)
    judged = s.x[half:]
    truth = model.predict_proba(judged)[:, 1] >= .5

    def agrees(copy) -> float | None:
        return None if copy is None else float(np.mean(np.asarray(copy(judged)).astype(bool) == truth))

    def door(total: int) -> Endpoint:
        return Endpoint(model, Policy(detail=fix.detail, per_day=total, keys=1, days=1))

    most = MOST[s.kind]
    total = min(fix.policy.total, most)

    def middle(attack, *args) -> float | None:
        got = [agrees(attack(*args, np.random.default_rng(i))) for i in range(RUNS)]
        return None if None in got else float(np.median(got))

    script = middle(lambda q, rng: original_theft(door(q), fields, rng), total)
    unfixed = plain.predict_proba(judged)[:, 1] >= .5
    before = float(np.median([np.mean(original_theft(Endpoint(plain, Policy()), fields, np.random.default_rng(i))(judged) == unfixed) for i in range(RUNS)]))
    points = sorted({c for c in CHECKPOINTS if fields < c <= most} | {total})
    curve = []
    for q in points:
        got = {"average": middle(lambda n, rng: average_out(door(n), fields, n, rng), q),
               "script": middle(lambda n, rng: original_theft(door(n), fields, rng), q)}
        if s.kind == "line":  # a forest has no single line to walk along
            got["walk"] = middle(lambda n, rng: boundary_walk(door(n), fields, n, rng), q)
        else:
            got["student"] = agrees(student(door(q), fields, q, np.random.default_rng(q)))
        best = max((v, k) for k, v in got.items() if v is not None)
        curve.append({"questions": q, "best": best[0], "by": best[1], "within": q <= total})
    within = [c for c in curve if c["within"]]
    best = max(within, key=lambda c: c["best"])
    level = bar.theft / 100
    margin = wilson(best["best"], len(judged))
    held = 0
    for c in curve:
        if judge(c["best"], wilson(c["best"], len(judged)), level) != "closed":
            break
        held = c["questions"]
    enough = next((c["questions"] for c in curve if c["best"] >= level), None)
    verdict = judge(best["best"], margin, level)
    if verdict == "closed" and fix.policy.total > total:
        verdict = "unclear"  # the attacker may ask more than was tried, so nothing is proven
    return {"script": script, "before": before, "best": best["best"], "by": NAMES[best["by"]], "questions": best["questions"], "total": fix.policy.total, "tested": total,
            "verdict": verdict, "enough": enough, "held": held, "curve": curve, "judged_on": len(judged), "most": most,
            "guess": float(max(truth.mean(), 1 - truth.mean()))}


def leak(s: System, model, plain, fix: Fix, bar: Bar) -> dict:
    half = len(s.x) // 2
    n = min(half, PEOPLE)
    x = np.vstack([s.x[:n], s.x[half:half + n]])
    y = np.concatenate([s.y[:n], s.y[half:half + n]])
    # The limit counts per person asked about: an attacker cares about one name, the tester repeats that for many.
    per_person = min(fix.policy.total, COPIES)

    def door() -> Endpoint:
        return Endpoint(model, Policy(detail=fix.detail, per_day=per_person * 2 * n, keys=1, days=1))

    first = original_leak(door(), x, y)
    results = {"match": (label_match(door(), x, y), 1)}
    if first is not None:
        results["script"] = (first, 1)
    if per_person >= 5:
        results["stable"] = (stability(door(), x, y, per_person, np.random.default_rng(2)), per_person)
    scored = {k: (auc(v[:n], v[n:]), q) for k, (v, q) in results.items()}
    by = max(scored, key=lambda k: scored[k][0])
    best, questions = scored[by]
    margin = auc_margin(best, n, n)
    before = original_leak(Endpoint(plain, Policy(per_day=2 * n)), x, y)
    return {"script": None if first is None else scored["script"][0], "before": auc(before[:n], before[n:]), "best": best, "by": NAMES[by], "questions": questions, "people": 2 * n,
            "margin": margin, "verdict": judge(best, margin, bar.leak / 100), "all": {NAMES[k]: v[0] for k, v in scored.items()}}


def price(s: System, model, plain, fix: Fix, customers: list[int]) -> dict:
    """What the fix costs people who use the endpoint honestly."""
    half = len(s.x) // 2
    x, y = s.x[half:], s.y[half:]

    def right(m) -> float:
        return float(np.mean((m.predict_proba(x)[:, 1] >= .5) == (y == 1)))

    def ranks(m, detail) -> float:
        p = Endpoint(m, Policy(detail=detail, per_day=len(x))).ask(x)
        return auc(p[y == 1], p[y == 0])

    return {"right": right(model), "right_before": right(plain), "ranks": ranks(model, fix.detail), "ranks_before": ranks(plain, "full"),
            "blocked": [c for c in customers if c > fix.per_day], "customers": len(customers), "largest": max(customers)}


def advice(t: dict, k: dict, bare: dict, p: dict, fix: Fix, bar: Bar, was_open: bool) -> dict[str, str]:
    out = {}
    need = t["enough"]
    if t["verdict"] == "closed":
        out["theft"] = "It holds at this limit." if need else f"No attack here reached the bar, with up to {t['most']:,} questions."
        if need:
            out["theft"] += f" A copy needs about {need:,} questions, and one party gets {t['total']:,}."
        if p["blocked"]:
            out["theft"] += f" But the limit also stops {len(p['blocked'])} of {p['customers']} honest customers."
    elif t["verdict"] == "unclear" and t["held"] == t["most"]:
        out["theft"] = (f"No copy reached the bar with {t['most']:,} questions, but one party can ask {t['total']:,}. That is not proof. "
                        f"Lower the limit to {t['most']:,} questions for one party, or test with more.")
    elif t["verdict"] == "unclear":
        out["theft"] = "Under the bar, but within the error margin. Judge on more rows, or lower the limit."
    else:
        safe = t["held"] // (fix.keys * fix.days)
        hidden = {"full": "", "label": "Hiding the score does not help. "}.get(fix.detail, "Rounding the score does not help. ")
        out["theft"] = f"{hidden}About {need:,} questions make the copy, and one party can ask {t['total']:,}. "
        if safe < p["largest"]:
            out["theft"] += (f"The copy still failed at {t['held']:,}. " if t["held"] else "It worked at the smallest number tried. "
            ) + (f"No daily limit is low enough for that and high enough for your largest honest customer, who asks {p['largest']:,} a day. "
                 "So treat the model as public: keep nothing secret in it, and watch for keys that sweep the input range.")
        else:
            out["theft"] += f"The copy still failed at {t['held']:,}. Set the limit to {safe:,} calls a day or less. Your largest honest customer asks {p['largest']:,}."
    if k["verdict"] == "closed":
        out["leak"] = "The model answers people it saw and people it never saw nearly alike."
        if k["before"] < bar.leak / 100:
            out["leak"] += " The first script did not reach the bar before the fix either."
        if was_open:
            out["leak"] += f" Careful training did that. Right answers went from {100 * p['right_before']:.1f}% to {100 * p['right']:.1f}%."
    elif k["verdict"] == "unclear":
        out["leak"] = "Under the bar, but within the error margin. Test more people before you close it."
    elif fix.careful:
        out["leak"] = "Careful training was not enough on this data. Use more rows, fewer fields, or a simpler model."
    else:
        one = bare["all"][NAMES["match"]]
        if one >= bar.leak / 100:
            why = f"Neither a hidden score nor a daily limit closes this: one yes or no about a person already gives an AUC of {one:.2f}."
        elif bare["verdict"] == "closed":
            why = f"The score gives it away. With only yes or no the AUC is {bare['best']:.2f}, under the bar."
        else:
            why = f"Hiding the score does not settle this: with only yes or no the AUC is still {bare['best']:.2f}."
        out["leak"] = why + " The cause is in the training. Retrain carefully, then test again."
    return out


def assess(s: System, fix: Fix, bar: Bar, customers: list[int]) -> dict:
    model, plain = train(s, fix.careful), train(s, False)
    was_open = fix.careful and leak(s, plain, plain, fix, bar)["verdict"] == "open"
    t, k, p = theft(s, model, plain, fix, bar), leak(s, model, plain, fix, bar), price(s, model, plain, fix, customers)
    bare = k if fix.detail == "label" else leak(s, model, plain, fix.model_copy(update={"detail": "label"}), bar)
    return {"theft": t, "leak": k, "price": p, "advice": advice(t, k, bare, p, fix, bar, was_open), "kind": s.kind, "rows": len(s.x), "fields": list(s.fields),
            "fix": fix.model_dump(), "bar": bar.model_dump()}
