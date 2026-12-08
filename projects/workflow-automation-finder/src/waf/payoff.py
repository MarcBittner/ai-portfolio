"""Before/after measurement from the process log: did the automation pay off?"""

from collections import defaultdict

from waf.data import CUSTOMERS, GO_LIVE_WEEK, WEEKS, process_log

PAID_OFF = 0.6
PARTIAL = 0.2


def measure(cid: str, step: str | None = None) -> dict:
    step = step or CUSTOMERS[cid]["live_step"]
    rows = [r for r in process_log(cid) if r["step"] == step]
    human = defaultdict(float)
    leftovers = defaultdict(float)
    for r in rows:
        if r["actor"] == "human":
            human[r["week"]] += r["minutes"] / 60
            if r["week"] >= GO_LIVE_WEEK:
                leftovers[r["reason"] or "exception"] += r["minutes"] / 60
    weekly = [round(human[w], 1) for w in range(1, WEEKS + 1)]
    before = sum(weekly[:GO_LIVE_WEEK - 1]) / (GO_LIVE_WEEK - 1)
    after = sum(weekly[GO_LIVE_WEEK - 1:]) / (WEEKS - GO_LIVE_WEEK + 1)
    reduction = 1 - after / before if before else 0.0
    rework = leftovers.get("integration_error", 0.0) / (WEEKS - GO_LIVE_WEEK + 1)
    if_fixed = 1 - max(after - rework, 0) / before if before else 0.0
    verdict = ("paid off" if reduction >= PAID_OFF else
               "partly paid off" if reduction >= PARTIAL else "did not pay off")
    return {"customer": cid, "step": step, "go_live_week": GO_LIVE_WEEK,
            "weekly_human_hours": weekly, "before_hours_week": round(before, 1),
            "after_hours_week": round(after, 1), "hours_saved_week": round(before - after, 1),
            "reduction": round(reduction, 2), "verdict": verdict,
            "rework_hours_week": round(rework, 1),
            "reduction_if_integration_fixed": round(if_fixed, 2)}
