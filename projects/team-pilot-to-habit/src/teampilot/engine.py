"""Runs a workflow design over past cases, gates the launch and reads adoption. The "agent" is a fixed stand-in
that reads anything and questions nothing."""

from .data import FLOWS

MODES = ("person", "rule", "agent", "approve")
APPROVE_SHARE = 0.25
SUGGESTED = {"read": "agent", "decide": "rule", "write": "approve"}
MIN_SAVED = 0.4


def catches(mode: str, kind: str, flaw: str) -> bool:
    if mode in ("person", "approve"):
        return True
    return mode == "rule" and (kind, flaw) in {("read", "missing"), ("decide", "limit")}


def run_case(flow: dict, modes: dict, case: dict) -> dict:
    trace, minutes, handed, wrong = [], 0.0, False, False
    open_flaws = [f for f in case["flaws"] if f != "messy"]
    messy = "messy" in case["flaws"]
    for s in flow["steps"]:
        mode = modes[s["key"]]
        if handed or mode == "person":
            minutes += s["minutes"]
            trace.append({"step": s["name"], "by": "person", "note": "done by hand"})
            open_flaws, messy = [], False
            continue
        caught = [f for f in open_flaws if catches(mode, s["kind"], f)]
        if caught or (messy and mode == "rule" and s["kind"] != "write"):
            minutes += s["minutes"]
            handed = True
            why = f"stopped: {', '.join(caught)}" if caught else "the rule cannot read this"
            trace.append({"step": s["name"], "by": "person", "note": why})
            open_flaws, messy = [], False
            continue
        if mode == "approve":
            minutes += s["minutes"] * APPROVE_SHARE
            trace.append({"step": s["name"], "by": "agent + approval", "note": f"drafted, approved ({s['tool']})"})
            messy = False
        else:
            trace.append({"step": s["name"], "by": mode, "note": f"done ({s['tool']})"})
        if s["kind"] == "write" and open_flaws:
            wrong = True
            trace[-1]["note"] = f"WRONG: acted despite {', '.join(open_flaws)}"
    outcome = "wrong" if wrong else "handed" if handed else "done"
    return {"id": case["id"], "text": case["text"], "outcome": outcome, "minutes": minutes, "trace": trace}


def run(key: str, modes: dict) -> dict:
    flow = FLOWS[key]
    rows = [run_case(flow, modes, c) for c in flow["cases"]]
    by_hand = sum(s["minutes"] for s in flow["steps"])
    with_flow = sum(r["minutes"] for r in rows) / len(rows)
    saved_share = 1 - with_flow / by_hand
    wrong = sum(r["outcome"] == "wrong" for r in rows)
    reasons = []
    if wrong:
        reasons.append(f"{wrong} of {len(rows)} past cases would have ended in {flow['harm']}.")
    if saved_share < MIN_SAVED:
        reasons.append(f"It saves {saved_share:.0%} of the time; the bar is {MIN_SAVED:.0%}.")
    return {
        "rows": rows,
        "wrong": wrong,
        "handed": sum(r["outcome"] == "handed" for r in rows),
        "by_hand_minutes": by_hand,
        "with_flow_minutes": round(with_flow, 1),
        "hours_saved_month": round((by_hand - with_flow) * flow["per_month"] / 60, 1),
        "go": not reasons,
        "reasons": reasons,
    }


def check_one(key: str, modes: dict, text: str, flaws: list[str]) -> dict:
    return run_case(FLOWS[key], modes, {"id": "yours", "text": text, "flaws": flaws})


def next_action(weeks: list[int], overrides: int) -> str:
    if weeks[-1] == 0 and max(weeks) <= 1:
        return "Sit with them for one real case and connect their tools."
    if weeks[-1] == 0:
        return "Ask to see the last drafts they rejected, fix that, and run one together."
    if overrides >= 3:
        return "Review the overrides and turn the repeated ones into rules."
    return "Ask them to show a colleague how they use it."


def adoption(key: str, modes: dict) -> dict:
    result = run(key, modes)
    flow = FLOWS[key]
    saved = result["by_hand_minutes"] - sum(r["minutes"] for r in result["rows"]) / len(result["rows"])
    people = []
    for name, weeks, overrides, note in flow["people"]:
        recurring = sum(w > 0 for w in weeks) >= 3 and weeks[-1] > 0
        people.append({"name": name, "weeks": weeks, "overrides": overrides, "note": note,
                       "recurring": recurring, "next": next_action(weeks, overrides)})
    last_week = sum(p["weeks"][-1] for p in people)
    return {
        "people": people,
        "recurring": sum(p["recurring"] for p in people),
        "planned_hours_month": result["hours_saved_month"],
        "measured_hours_month": round(min(last_week * 4.33, flow["per_month"]) * saved / 60, 1),
        "runs_last_week": last_week,
    }
