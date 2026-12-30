"""Verdicts on four kinds of robotics claims, from counts alone. 95% intervals: Wilson for rates, exact Poisson for events per hour."""
from __future__ import annotations

import math

Z = 1.959964
SUPPORTED, NOT_SHOWN, CONTRADICTED = "supported", "not shown", "contradicted"


def wilson(k: float, n: int) -> tuple[float, float]:
    p = k / n
    d = 1 + Z * Z / n
    mid = (p + Z * Z / (2 * n)) / d
    half = Z * math.sqrt(p * (1 - p) / n + Z * Z / (4 * n * n)) / d
    return max(0.0, mid - half), min(1.0, mid + half)


def trials_needed(rate: float, target: float) -> int | None:
    """Trials, at this observed rate, before the lower bound reaches the target. None if more trials cannot get there."""
    if rate <= target:
        return None
    lo, hi = 0, 1
    while wilson(rate * hi, hi)[0] < target:
        lo, hi = hi, hi * 2
        if hi > 10**9:
            return None
    while hi - lo > 1:
        mid = (lo + hi) // 2
        lo, hi = (lo, mid) if wilson(rate * mid, mid)[0] >= target else (mid, hi)
    return hi


def judge_rate(k: int, n: int, target: float) -> str:
    low, high = wilson(k, n)
    if low >= target:
        return SUPPORTED
    return CONTRADICTED if high < target else NOT_SHOWN


def _cdf(k: int, lam: float) -> float:
    return math.fsum(math.exp(i * math.log(lam) - lam - math.lgamma(i + 1)) for i in range(k + 1))


def poisson(k: int) -> tuple[float, float]:
    """Exact 95% interval for the expected count, given k observed."""
    def solve(count: int, p: float) -> float:
        lo, hi = 1e-12, count + 10 * math.sqrt(count + 1) + 10
        for _ in range(60):
            mid = (lo + hi) / 2
            lo, hi = (mid, hi) if _cdf(count, mid) > p else (lo, mid)
        return lo

    return (solve(k - 1, 0.975) if k else 0.0), solve(k, 0.025)


def pct(x: float) -> str:
    return f"{100 * x:.1f}%"


def success(c: dict) -> dict:
    target, k, n, left_out = c["claimed_pct"] / 100, c["successes"], c["trials"], c["left_out"]
    total = n + left_out
    low, high = wilson(k, total)
    verdict = judge_rate(k, total, target)
    facts = [f"Reported: {k} of {n} picks, {pct(k / n)}."]
    if left_out:
        facts.append(f"Counting the {left_out} runs left out as failures: {k} of {total}, {pct(k / total)}.")
    facts.append(f"95% range on all runs: {pct(low)} to {pct(high)}. Claim: {pct(target)}.")
    ask = None
    if left_out:
        ask = f"Why were {left_out} runs left out, and what happened in each?"
    if verdict != SUPPORTED:
        need = trials_needed(k / total, target)
        more = (f"At {pct(k / total)}, about {need:,} trials are needed to show {pct(target)}." if need
                else f"More trials at today's rate cannot show {pct(target)}; performance has to improve.")
        ask = f"{ask} {more}" if ask else more
    return {"title": "Pick success rate", "claim": f"{pct(target)} pick success", "verdict": verdict, "facts": facts, "ask": ask}


def unseen(c: dict) -> dict:
    target = c["claimed_pct"] / 100
    ks, ns, ku, nu = c["seen_successes"], c["seen_trials"], c["new_successes"], c["new_trials"]
    low, high = wilson(ku, nu)
    verdict = judge_rate(ku, nu, target)
    facts = [f"Objects seen in training: {pct(ks / ns)} ({ks} of {ns}).",
             f"Objects never seen: {pct(ku / nu)} ({ku} of {nu}), 95% range {pct(low)} to {pct(high)}.",
             f"Blended figure a slide could show: {pct((ks + ku) / (ns + nu))}."]
    ask = None if verdict == SUPPORTED else "How were the new objects chosen, and were any used to tune the model? Ask for a list and a fresh held-out set."
    return {"title": "Works on new objects", "claim": f"{pct(target)} on objects never seen", "verdict": verdict, "facts": facts, "ask": ask}


def latency(c: dict) -> dict:
    budget, ms = c["budget_ms"], sorted(c["samples_ms"])
    n = len(ms)
    within = sum(x <= budget for x in ms)
    def rank(q: float) -> float:
        return ms[max(0, math.ceil(q * n) - 1)]

    verdict = judge_rate(within, n, 0.99)
    facts = [f"{n:,} cycles measured: median {rank(0.5):g} ms, 99th percentile {rank(0.99):g} ms, worst {ms[-1]:g} ms.",
             f"{pct(within / n)} finished within {budget:g} ms; the test here asks for 99% of cycles."]
    ask = None
    if verdict != SUPPORTED:
        ask = "Measure on the robot's own computer, under load, with the network in the path if the cloud is used."
        need = trials_needed(within / n, 0.99)
        if need:
            ask += f" About {need:,} cycles at this rate would show it."
    return {"title": "Control loop time", "claim": f"runs within {budget:g} ms", "verdict": verdict, "facts": facts, "ask": ask}


def autonomy(c: dict) -> dict:
    limit, hours, k = c["claimed_per_hour"], c["hours"], c["interventions"]
    low, high = (x / hours for x in poisson(k))
    verdict = SUPPORTED if high <= limit else CONTRADICTED if low > limit else NOT_SHOWN
    facts = [f"Human interventions: {k} in {hours:g} hours, {k / hours:.3f} per hour.",
             f"95% range: {low:.3f} to {high:.3f} per hour. Claim: at most {limit:g}."]
    ask = None
    if verdict != SUPPORTED:
        ask = "Get the raw intervention log, including remote takeovers and restarts."
        if verdict == NOT_SHOWN:
            ask += f" Even with no intervention at all, {math.ceil(3.689 / limit):,} hours are needed to show this limit."
    return {"title": "Autonomy", "claim": f"at most {limit:g} interventions per hour", "verdict": verdict, "facts": facts, "ask": ask}


CHECKS = {"success": success, "unseen": unseen, "latency": latency, "autonomy": autonomy}


def review(deal: dict) -> dict:
    results = [{"kind": k, **CHECKS[k](deal[k])} for k in CHECKS if deal.get(k)]
    count = {v: sum(r["verdict"] == v for r in results) for v in (SUPPORTED, NOT_SHOWN, CONTRADICTED)}
    if count[CONTRADICTED]:
        call = "Do not advance on these claims as stated."
    elif count[NOT_SHOWN]:
        call = "Ask for more evidence before a partner meeting."
    else:
        call = "The evidence carries these claims. Move on to customers and market."
    lines = [f"DILIGENCE MEMO: {deal['name']}", "", f"Recommendation: {call}",
             f"Claims checked: {len(results)}. Supported {count[SUPPORTED]}, not shown {count[NOT_SHOWN]}, contradicted {count[CONTRADICTED]}."]
    for r in results:
        lines += ["", f"{r['title']}: \"{r['claim']}\" is {r['verdict'].upper()}."] + [f"  {f}" for f in r["facts"]]
    asks = [f"- {r['title']}: {r['ask']}" for r in results if r["ask"]]
    if asks:
        lines += ["", "Ask the founders:"] + asks
    lines += ["", "Limits: counts as entered, trials assumed independent. This does not judge the market, the team or whether the test matches the customer's floor."]
    return {"recommendation": call, "counts": count, "results": results, "memo": "\n".join(lines)}
