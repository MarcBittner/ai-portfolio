"""Scores a reader against the known answers, prices three ways of running it, and says which one it has earned."""
from math import ceil, exp, lgamma, log, log1p

CLOCK = ("error", "info", "hardship")
TRUTHS = (*CLOCK, "general")
NAMES = {"error": "notice of error", "info": "request for information", "hardship": "payment hardship",
         "general": "ordinary mail"}
WORKING_DAYS = 21


def outcome(truth: str, route: str) -> str:
    if route == truth:
        return "right"
    if route == "person":
        return "person"
    if route == "general":
        return "missed"
    return "false_alarm" if truth == "general" else "wrong_desk"


def _at_most(k: int, n: int, p: float) -> float:
    """Chance of k misses or fewer in n letters. Logarithms, because the binomial numbers outgrow a float."""
    return sum(exp(lgamma(n + 1) - lgamma(i + 1) - lgamma(n - i + 1) + i * log(p) + (n - i) * log1p(-p)) for i in range(k + 1))


def upper_bound(k: int, n: int) -> float:
    """Exact one-sided 95% upper limit (Clopper-Pearson) for the true rate after k misses in n letters."""
    if k >= n:
        return 1.0
    lo, hi = 0.0, 1.0
    for _ in range(50):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if _at_most(k, n, mid) > 0.05 else (lo, mid)
    return hi


def letters_needed(k: int, tolerance: float) -> int:
    """The smallest number of clock letters that shows a rate under the tolerance when k of them are missed."""
    low, high = k, 2 * k + 1
    while _at_most(k, high, tolerance) > 0.05:
        low, high = high, 2 * high
    while high - low > 1:
        mid = (low + high) // 2
        low, high = (mid, high) if _at_most(k, mid, tolerance) > 0.05 else (low, mid)
    return high


def tally(letters: list[dict], answers: dict[str, dict]) -> dict:
    t = {"n": len(letters), "clock": 0, "right": 0, "missed": 0, "wrong_desk": 0, "false_alarm": 0, "person": 0}
    for x in letters:
        t["clock"] += x["truth"] != "general"
        t[outcome(x["truth"], answers[x["id"]]["route"])] += 1
    return t


def _mode(mode: str, rates: dict, shares: dict, worst_rate: float, v: dict, today: float) -> dict:
    """`read` is the share of mail filed as ordinary that a person still reads."""
    read = {"shadow": 1.0, "sampling": v["sample_pct"] / 100, "hands_off": 0.0}[mode]
    minutes = missed = 0.0
    for truth, share in shares.items():
        n = v["volume"] * share
        for route, p in rates[truth].items():
            if route == "person":
                each = v["read_min"]
            elif route == "general":
                each = v["read_min"] * read
            else:
                each = v["confirm_min"] + (0 if route == truth else v["reroute_min"])
            minutes += n * p * each
        if truth != "general":
            missed += n * rates[truth].get("general", 0) * (1 - read)
    worst = v["volume"] * (1 - shares["general"]) * worst_rate * (1 - read)
    labour = minutes / 60 * v["rate"]
    base = today - labour - v["running"]
    return {"mode": mode, "hours": round(minutes / 60, 1), "cost": round(labour + v["running"], 2),
            "missed": round(missed, 2), "missed_worst": round(worst, 2), "net": round(base - missed * v["miss_cost"], 2),
            "net_worst": round(base - worst * v["miss_cost"], 2)}


def judge(letters: list[dict], answers: list[dict], v: dict) -> dict:
    by_id = {a["id"]: a for a in answers}
    letters = [x for x in letters if x["id"] in by_id]
    held = [x for x in letters if x["set"] == "held"]
    practice, h = (tally([x for x in letters if x["set"] == s], by_id) for s in ("practice", "held"))
    tol, k, n = v["tolerance_pct"] / 100, h["missed"], h["clock"]
    upper = upper_bound(k, n)
    need = letters_needed(k, tol)
    clock_share = sum(v[f"share_{t}"] for t in CLOCK) / 100
    per_day = v["volume"] * clock_share / WORKING_DAYS
    shares = {**{t: v[f"share_{t}"] / 100 for t in CLOCK}, "general": 1 - clock_share}
    out = {"practice": practice, "held": h, "upper": round(upper, 4), "need_total": need, "need_more": max(0, need - n),
           "need_days": ceil(max(0, need - n) / per_day - 1e-9) if per_day else None, "modes": [],
           "today": {"hours": round(v["volume"] * v["read_min"] / 60, 1),
                     "cost": round(v["volume"] * v["read_min"] / 60 * v["rate"], 2)}}

    absent = [t for t in TRUTHS if shares[t] > 0 and not any(x["truth"] == t for x in held)]
    if absent or not n:
        why = (f"The held-back set has no letter of this type: {', '.join(NAMES[t] for t in absent)}. Add some."
               if held and absent else "No letters are held back, so nothing here shows how it reads mail it has not seen."
               if not held else "The held-back set has no letter with a clock. Add some.")
        out["gate"] = {"status": "cannot", "why": why}
        return out

    rates = {}
    for t in TRUTHS:
        mine = [by_id[x["id"]]["route"] for x in held if x["truth"] == t]
        rates[t] = {r: mine.count(r) / len(mine) for r in set(mine)}
    out["modes"] = [_mode(m, rates, shares, upper, v, out["today"]["cost"]) for m in ("shadow", "sampling", "hands_off")]
    sampling = out["modes"][1]
    pct = f"{upper * 100:.0f}%"
    if upper > tol and k:
        gate = {"status": "not_yet",
                "why": f"It filed {k} of {n} unseen letters with a legal clock as ordinary mail. Nobody would have "
                       "answered them in time."}
    elif practice["missed"]:
        gate = {"status": "not_yet",
                "why": f"No unseen letter was missed, but the sheet still files {practice['missed']} practice "
                       f"{'letter' if practice['missed'] == 1 else 'letters'} with a legal clock as ordinary mail. "
                       "You know about it, so fix it first."}
    elif sampling["net"] <= 0:
        gate = {"status": "not_worth",
                "why": "It does not pay. Once people read what it hands over and spot-check the rest, the month costs as "
                       "much as today or more."}
    elif upper > tol:
        gate = {"status": "shadow",
                "why": f"No miss in {n} unseen letters with a clock. That is too few: the true miss rate could still be "
                       f"{pct}. Let it sort while a person reads everything, until {out['need_more']} more pass "
                       "without a miss."}
    else:
        gate = {"status": "release",
                "why": f"{k} missed of {n} unseen letters with a clock. The true miss rate is below "
                       f"{v['tolerance_pct']:g}% with 95% confidence. Keep reading {v['sample_pct']:g}% of the mail it "
                       "files as ordinary."}
    out["gate"] = gate
    return out
