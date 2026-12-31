"""Order the requests, place each in a quarter, and work out what the vendor contracts give back."""
import math
from datetime import timedelta

from .data import BY_ID, CONTRACTS, REQUESTS, TODAY

QUARTERS = [f"Q{q} {y}" for y in (2027, 2028) for q in (1, 2, 3, 4)]
SPARE = 1.1  # seats kept above those in use


def contracts() -> list[dict]:
    out = []
    for name, cost, bought, used, renews, notice in CONTRACTS:
        by = renews - timedelta(days=notice)
        keep = min(bought, math.ceil(used * SPARE))
        days = (by - TODAY).days
        out.append({"name": name, "cost_k": cost, "bought": bought, "used": used, "renews": renews.isoformat(), "notice_by": by.isoformat(),
                    "days_left": days, "missed": days < 0, "save_k": 0 if days < 0 else round(cost * (bought - keep) / bought)})
    return sorted(out, key=lambda c: c["notice_by"])


def _order(dropped: set[str]) -> tuple[list[str], dict[str, str]]:
    left_out = {i: "Taken out by you." for i in dropped}
    changed = True
    while changed:
        changed = False
        for r in REQUESTS:
            gone = [d for d in r["after"] if d in left_out]
            if r["id"] not in left_out and gone:
                left_out[r["id"]] = f"Depends on {BY_ID[gone[0]]['name']}, which is out."
                changed = True
    live = [r for r in REQUESTS if r["id"] not in left_out]
    first: set[str] = set()

    def need(i):
        first.add(i)
        for d in BY_ID[i]["after"]:
            need(d)

    for r in live:
        if r["launch"]:
            need(r["id"])
    done: list[str] = []
    while len(done) < len(live):
        ready = [r for r in live if r["id"] not in done and all(d in done for d in r["after"])]
        done.append(min(ready, key=lambda r: (r["id"] not in first, -r["value_k"] / r["cost_k"], r["id"]))["id"])
    return done, left_out


def plan(budget_k: int, leads: int, launch_q: int, reclaim: bool, dropped: set[str]) -> dict:
    """launch_q: index into QUARTERS; a system is in time when it is finished before that quarter."""
    rows = contracts()
    freed = sum(c["save_k"] for c in rows) if reclaim else 0
    pot = [budget_k + freed, budget_k + freed]
    busy = [0] * len(QUARTERS)
    end: dict[str, int] = {}
    placed: dict[str, dict] = {}
    order, left_out = _order(dropped)
    for i in order:
        r = BY_ID[i]
        length = r["quarters"] + (1 if r["control"] else 0)  # one more quarter to test and sign off
        if any(d not in end for d in r["after"]):
            left_out[i] = "What it depends on did not fit."
            continue
        ready = max((end[d] + 1 for d in r["after"]), default=0)
        held = ""
        for s in range(ready, len(QUARTERS) - length + 1):
            if pot[s // 4] < r["cost_k"]:
                held = "money"
            elif any(busy[q] >= leads for q in range(s, s + length)):
                held = "lead"
            else:
                pot[s // 4] -= r["cost_k"]
                for q in range(s, s + length):
                    busy[q] += 1
                end[i] = s + length - 1
                why = []
                if r["after"]:
                    why.append("after " + " and ".join(BY_ID[d]["name"] for d in r["after"]))
                if held:
                    why.append("waited for " + ("the next year's money" if held == "money" else "a free project lead"))
                if r["control"]:
                    why.append(f"one extra quarter for {r['control']} testing and sign-off")
                placed[i] = {"start": s, "end": end[i], "why": "; ".join(why) or "can start at once"}
                break
        if i not in placed:
            why = {"money": "No money left for it.", "lead": "No project lead free long enough."}
            left_out[i] = why.get(held, "It cannot finish by the end of 2028.")
    needed = [r for r in REQUESTS if r["launch"]]
    late = [r["name"] for r in needed if r["id"] not in end or end[r["id"]] >= launch_q]
    spent = [sum(BY_ID[i]["cost_k"] for i, p in placed.items() if p["start"] // 4 == y) for y in (0, 1)]
    # value counts from the quarter after finish, to the end of 2029
    value = sum(BY_ID[i]["value_k"] * (11 - p["end"]) / 4 for i, p in placed.items())
    run = sum(BY_ID[i]["run_k"] * (11 - p["end"]) / 4 for i, p in placed.items())
    cost = sum(spent)
    return {"placed": placed, "left_out": left_out, "late": late, "holds": not late, "launch": QUARTERS[launch_q], "freed_k": freed,
            "spent_k": spent, "budget_k": pot[0] + spent[0], "value_k": round(value), "run_k": round(run), "cost_k": cost,
            "net_k": round(value - run - cost), "quarters": QUARTERS, "contracts": rows}


def brief(p: dict) -> str:
    start_now = [BY_ID[i]["name"] for i, x in p["placed"].items() if x["start"] == 0]
    soon = [c for c in p["contracts"] if 0 <= c["days_left"] <= 90 and c["save_k"]]
    lines = [
        f"Launch quarter: {p['launch']}. " + ("Every system the launch needs is finished before it." if p["holds"]
                                              else f"NOT READY: {len(p['late'])} needed systems finish too late: {', '.join(p['late'])}."),
        f"Spend over two years: ${p['cost_k']}k. Value to end of 2029: ${p['value_k']}k, less ${p['run_k']}k to run. Net: ${p['net_k']}k.",
        "Start this quarter: " + (", ".join(start_now) or "nothing") + ".",
    ]
    if soon:
        due = "; ".join(f"give notice on {c['name']} by {c['notice_by']} (${c['save_k']}k a year)" for c in soon)
        lines.append(f"Decisions due within 90 days: {due}.")
    if p["left_out"]:
        lines.append("Not in the plan: " + ", ".join(BY_ID[i]["name"] for i in p["left_out"]) + ".")
    return "\n".join(lines)
