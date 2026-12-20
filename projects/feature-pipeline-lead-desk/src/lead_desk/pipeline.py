"""Stage gates, reach-ranked queue, review load and stuck detection. All deterministic."""

import copy
import math

from lead_desk.data import SLA_DAYS, STAGES, TASKS, TEAM


def seed() -> list[dict]:
    return copy.deepcopy(TASKS)


def needs_two_reviewers(task: dict) -> bool:
    return task["risk"] == "high"


def load(tasks: list[dict]) -> dict:
    out = {}
    for name, p in TEAM.items():
        owned = sum(t["effort"] for t in tasks if t["owner"] == name and t["stage"] in ("build", "spec", "inception"))
        reviews = sum(1 for t in tasks if t["reviewer"] == name and t["stage"] == "review")
        out[name] = {"build_days": owned, "reviews": reviews, "capacity": p["capacity"],
                     "pct": round(100 * (owned + reviews) / p["capacity"]), "can_review": p["can_review"]}
    return out


def suggest_reviewer(task: dict, tasks: list[dict]) -> str | None:
    ld = load(tasks)
    cands = [n for n, v in ld.items() if v["can_review"] and n != task["owner"]]
    return min(cands, key=lambda n: (ld[n]["pct"], n)) if cands else None


def gate(task: dict, tasks: list[dict]) -> list[str]:
    """Reasons the task may not move to the next stage; empty list means it may."""
    s = task["stage"]
    if s == "released":
        return ["already released"]
    why = []
    if s == "build" and not task["spec_done"]:
        why.append("no written spec")
    if s == "build" and not task["reviewer"] and suggest_reviewer(task, tasks) is None:
        why.append("no reviewer available")
    if s == "review":
        if not task["reviewer"]:
            why.append("no reviewer assigned")
        if task["reviewer"] == task["owner"]:
            why.append("author cannot review own change")
        if needs_two_reviewers(task) and not task.get("second_reviewer"):
            why.append("high-risk change needs a second reviewer (money, deadline or court filing)")
    if s == "qa" and not task["qa_evidence"]:
        why.append("QA evidence missing: attach the passing test run and a walk of the real flow")
    return why


def advance(tasks: list[dict], task_id: str) -> dict:
    task = next((t for t in tasks if t["id"] == task_id), None)
    if task is None:
        return {"ok": False, "reasons": ["unknown task"]}
    reasons = gate(task, tasks)
    if reasons:
        return {"ok": False, "reasons": reasons, "task": task_id}
    i = STAGES.index(task["stage"])
    nxt = STAGES[i + 1]
    task["stage"], task["days_in_stage"] = nxt, 0
    if nxt == "spec":
        task["spec_done"] = True
    if nxt == "review":
        task["reviewer"] = suggest_reviewer(task, tasks)
        task["review_done"] = False
    if nxt == "qa":
        task["review_done"] = True
        task["qa_evidence"] = False
    return {"ok": True, "task": task_id, "to": nxt, "reviewer": task["reviewer"]}


def fix(tasks: list[dict], task_id: str, what: str) -> dict:
    task = next((t for t in tasks if t["id"] == task_id), None)
    if task is None:
        return {"ok": False, "reasons": ["unknown task"]}
    if what == "second_reviewer":
        pick = [n for n, v in load(tasks).items() if v["can_review"] and n not in (task["owner"], task["reviewer"])]
        if not pick:
            return {"ok": False, "reasons": ["no one else can review"]}
        task["second_reviewer"] = pick[0]
        return {"ok": True, "second_reviewer": pick[0]}
    if what == "qa_evidence":
        task["qa_evidence"] = True
        return {"ok": True}
    return {"ok": False, "reasons": ["unknown fix"]}


def ranked(tasks: list[dict]) -> list[dict]:
    """People helped per engineer-day, open work only."""
    rows = []
    for t in tasks:
        if t["stage"] == "released":
            continue
        rows.append({"id": t["id"], "title": t["title"], "reach": t["reach"], "effort": t["effort"],
                     "per_day": round(t["reach"] / t["effort"]), "risk": t["risk"], "stage": t["stage"]})
    return sorted(rows, key=lambda r: (-r["per_day"], r["id"]))


def tradeoff(tasks: list[dict], budget_days: int) -> dict:
    """Pick open work by reach per day within a budget; report what the next-best option gives up."""
    chosen, left = [], budget_days
    rest = ranked(tasks)
    skipped = []
    for r in rest:
        if r["effort"] <= left:
            chosen.append(r)
            left -= r["effort"]
        else:
            skipped.append(r)
    return {
        "budget_days": budget_days, "used_days": budget_days - left,
        "reach": sum(r["reach"] for r in chosen), "chosen": [r["id"] for r in chosen],
        "left_out": [{"id": r["id"], "reach": r["reach"], "effort": r["effort"]} for r in skipped],
    }


def stuck(tasks: list[dict]) -> list[dict]:
    return [{"id": t["id"], "stage": t["stage"], "days": t["days_in_stage"], "sla": SLA_DAYS[t["stage"]],
             "owner": t["owner"]}
            for t in tasks if t["stage"] in SLA_DAYS and t["days_in_stage"] > SLA_DAYS[t["stage"]]]


def bouncing(tasks: list[dict]) -> list[str]:
    return [t["id"] for t in tasks if t["qa_bounces"] >= 2]


def metrics(tasks: list[dict]) -> dict:
    ld = load(tasks)
    over = [n for n, v in ld.items() if v["pct"] > 100]
    return {
        "open": sum(1 for t in tasks if t["stage"] != "released"),
        "released": sum(1 for t in tasks if t["stage"] == "released"),
        "released_reach": sum(t["reach"] for t in tasks if t["stage"] == "released"),
        "in_review": sum(1 for t in tasks if t["stage"] == "review"),
        "stuck": len(stuck(tasks)),
        "overloaded": over,
        "reach_open": sum(t["reach"] for t in tasks if t["stage"] != "released"),
        "max_load_pct": max(v["pct"] for v in ld.values()),
        "avg_per_day": math.floor(sum(r["per_day"] for r in ranked(tasks)) / max(1, len(ranked(tasks)))),
    }
