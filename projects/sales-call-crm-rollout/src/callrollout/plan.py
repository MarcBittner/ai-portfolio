"""Picks, per CRM field, who reads it and whether the value may be written unseen.

Every answer on the labelled calls is one of four states:
R right, W wrong, M nothing found though the call says it, E nothing found and the call does not say it.
"""
from functools import lru_cache
from math import comb

import numpy as np
from pydantic import BaseModel, Field

CONFIDENCE = 0.95
MODELS = ("small", "large", "run")


class Settings(BaseModel):
    reps: int = Field(2500, ge=1, le=100_000)
    calls_per_day: float = Field(4, gt=0, le=200)
    work_days: int = Field(21, ge=1, le=31)
    budget: float = Field(2500, ge=0, le=10_000_000)
    call_tokens: int = Field(6000, ge=1, le=1_000_000)
    prompt_tokens: int = Field(400, ge=0, le=1_000_000)
    answer_tokens: int = Field(20, ge=0, le=1_000_000)
    small_in: float = Field(1, ge=0, le=10_000)
    small_out: float = Field(5, ge=0, le=10_000)
    large_in: float = Field(5, ge=0, le=10_000)
    large_out: float = Field(25, ge=0, le=10_000)
    run_price: float = Field(0.02, ge=0, le=1000)
    rep_hourly: float = Field(60, ge=0, le=10_000)
    type_s: float = Field(30, ge=0, le=3600)
    confirm_s: float = Field(5, ge=0, le=3600)
    fix_s: float = Field(300, ge=0, le=36_000)

    @property
    def calls_month(self) -> float:
        return self.reps * self.calls_per_day * self.work_days

    def read_cost(self, model: str) -> float:
        if model == "run":
            return self.run_price
        return (self.prompt_tokens + self.call_tokens) * getattr(self, f"{model}_in") / 1e6

    def answer_cost(self, model: str) -> float:
        return 0.0 if model == "run" else self.answer_tokens * getattr(self, f"{model}_out") / 1e6


@lru_cache(maxsize=4096)
def upper(wrong: int, n: int) -> float:
    """Highest true error rate, in 100 calls, that still fits `wrong` errors in `n` (Clopper-Pearson, one-sided)."""
    if wrong >= n:
        return 100.0
    lo, hi = wrong / n, 1.0
    for _ in range(60):
        mid = (lo + hi) / 2
        seen = sum(comb(n, k) * mid**k * (1 - mid) ** (n - k) for k in range(wrong + 1))
        lo, hi = (mid, hi) if seen > 1 - CONFIDENCE else (lo, mid)
    return 100 * hi


@lru_cache(maxsize=4096)
def calls_needed(wrong: int, limit: float) -> int | None:
    """How many labelled calls would clear the limit if no further error turned up."""
    return next((n for n in range(max(wrong, 1), 1000) if upper(wrong, n) <= limit), None)


def chain(parts: list[list[str]]) -> tuple[list[str], list[int]]:
    """The first part that finds a value wins. Returns the states and, per part, the calls it was asked about."""
    states, asked = list(parts[0]), [(1 << len(parts[0])) - 1]
    for later in parts[1:]:
        open_calls = [i for i, x in enumerate(states) if x in "ME"]
        asked.append(sum(1 << i for i in open_calls))
        for i in open_calls:
            states[i] = later[i]
    return states, asked


def option_names(sources: dict) -> list[str]:
    out = ["hand", "rules", "rules+small", "small", "rules+large", "large", "small+large", "rules+small+large"]
    return out + (["rules+run", "run"] if "run" in sources else [])


def score(option: str, field: str, sources: dict, s: Settings, limit: float) -> dict:
    """One way to fill one field: what it got right, the rep's seconds, and which calls each model must read."""
    parts = option.split("+")
    states, asked = chain([sources[p][field] for p in parts])
    n = len(states)
    right, wrong, missed, empty = (states.count(x) for x in "RWME")
    blanks = missed * s.type_s + empty * s.confirm_s
    auto = blanks + wrong * s.fix_s
    confirm = blanks + (right + wrong) * s.confirm_s + wrong * s.type_s
    bound = upper(wrong, n)
    proven = option != "hand" and bound <= limit
    mode = "hand" if option == "hand" else "auto" if proven and auto < confirm else "confirm"
    masks = {p: a for p, a in zip(parts, asked, strict=True) if p in MODELS}
    seconds = {"auto": auto, "confirm": confirm, "hand": blanks}[mode]
    return {"option": option, "right": right, "wrong": wrong, "missed": missed, "empty": empty, "upper": bound,
            "proven": proven, "mode": mode, "seconds": seconds,
            "needed": None if proven or option == "hand" else calls_needed(wrong, limit),
            "asked": {m: a.bit_count() for m, a in masks.items()}, "masks": masks, "states": "".join(states),
            "answers": sum(a.bit_count() * s.answer_cost(m) for m, a in masks.items())}


def useful(rows: list[dict], models: list[str]) -> list[dict]:
    """Leaves out an option that another one matches or beats on rep time, answers, parts and every call read."""
    def beats(a: dict, b: dict) -> bool:
        return (a["seconds"] <= b["seconds"] and a["answers"] <= b["answers"]
                and a["option"].count("+") <= b["option"].count("+")
                and all(a["masks"].get(m, 0) & ~b["masks"].get(m, 0) == 0 for m in models))

    kept: list[dict] = []
    for r in sorted(rows, key=lambda r: r["option"].count("+")):
        if not any(beats(k, r) for k in kept):
            kept = [k for k in kept if not beats(r, k)] + [r]
    return kept


def search(rows: list[list[dict]], models: list[str], s: Settings, scale: float) -> tuple[list[str], list[str], bool]:
    """Best mix inside the budget (without one when nothing fits), best mix without a budget, and whether
    nothing fits. One option of the first field at
    a time, so the whole grid is never in memory. A tie goes to the smaller bill, then to fewer parts.
    """
    inside = anywhere = None
    for first in rows[0]:
        slices = [[first], *rows[1:]]
        masks = {m: np.zeros(1, dtype=np.uint64) for m in models}
        answers, seconds, parts = np.zeros(1), np.zeros(1), np.zeros(1, dtype=np.int16)
        for options in slices:
            answers = (answers[:, None] + np.array([r["answers"] for r in options])).ravel()
            seconds = (seconds[:, None] + np.array([r["seconds"] for r in options])).ravel()
            parts = (parts[:, None] + np.array([r["option"].count("+") for r in options], dtype=np.int16)).ravel()
            for m in models:
                bits = np.array([r["masks"].get(m, 0) for r in options], dtype=np.uint64)
                masks[m] = (masks[m][:, None] | bits).ravel()
        bill = scale * (answers + sum(np.bitwise_count(masks[m]) * s.read_cost(m) for m in models))
        total = bill + scale * seconds / 3600 * s.rep_hourly

        def best(goal: np.ndarray, before: tuple | None, slices=slices, bill=bill, parts=parts) -> tuple | None:
            low = goal.min()
            if not np.isfinite(low):
                return before
            close = np.flatnonzero(goal <= low + 1e-6)
            i = int(close[np.lexsort((parts[close], np.round(bill[close], 6)))[0]])
            at = np.unravel_index(i, [len(x) for x in slices])
            found = (round(float(goal[i]), 5), round(float(bill[i]), 5), int(parts[i]),
                     [x[int(j)]["option"] for x, j in zip(slices, at, strict=True)])
            return min(found, before, key=lambda x: x[:3]) if before else found

        inside = best(np.where(bill <= s.budget + 1e-9, total, np.inf), inside)
        anywhere = best(total, anywhere)
    return (inside or anywhere)[3], anywhere[3], inside is None


def solve(sources: dict, s: Settings, limits: dict[str, float], pins: dict[str, str]) -> dict:
    """Cheapest mix for the month, rep time plus model bill, with the bill inside the budget.

    Checks every mix. They cannot be priced field by field, because a call a model has read for one field
    costs almost nothing more for the next.
    """
    fields = list(sources["rules"])
    names, models = option_names(sources), [m for m in MODELS if m in sources]
    n = len(sources["rules"][fields[0]])
    scale = s.calls_month / n
    table = {f: [score(o, f, sources, s, limits[f]) for o in names] for f in fields}
    allowed = {f: useful([r for r in table[f] if pins.get(f, r["option"]) == r["option"]], models) for f in fields}
    pick, free, over = search([allowed[f] for f in fields], models, s, scale)
    pick, free = (dict(zip(fields, x, strict=True)) for x in (pick, free))

    def month(choice: dict[str, str]) -> dict:
        rows = [table[f][names.index(choice[f])] for f in fields]
        reads = {}
        for m in models:
            mask = 0
            for r in rows:
                mask |= r["masks"].get(m, 0)
            reads[m] = mask.bit_count()
        reading = scale * sum(reads[m] * s.read_cost(m) for m in models)
        answering = scale * sum(r["answers"] for r in rows)
        hours = scale * sum(r["seconds"] for r in rows) / 3600
        unseen = [r for r in rows if r["mode"] == "auto"]
        most = s.calls_month * sum(r["upper"] for r in unseen) / 100
        return {"bill": reading + answering, "reading": reading, "answering": answering, "hours": hours, "reads": reads,
                "total": reading + answering + hours * s.rep_hourly,
                "unseen_wrong": scale * sum(r["wrong"] for r in unseen),
                "unseen_upper": most, "unseen_upper_cost": most * s.fix_s / 3600 * s.rep_hourly}

    now = month(pick)
    out = {}
    for f in fields:
        options = []
        for r in table[f]:
            there = month({**pick, f: r["option"]})
            swap = {k: there[k] - now[k] for k in ("total", "bill", "hours")}
            swap["over_budget"] = there["bill"] > s.budget + 1e-9
            swap["new_bill"] = there["bill"]
            options.append({**{k: v for k, v in r.items() if k != "masks"}, "swap": swap})
        chosen = next(r for r in options if r["option"] == pick[f])
        out[f] = {"chosen": pick[f], "mode": chosen["mode"], "pinned": f in pins, "limit": limits[f],
                  "options": options}
    compare = {"hand": month(dict.fromkeys(fields, "hand")), "large": month(dict.fromkeys(fields, "large"))}
    return {"fields": out, **now, "over_budget": over, "budget": s.budget, "calls_month": s.calls_month, "n": n,
            "compare": compare, "free": {**month(free), "chosen": free}}
