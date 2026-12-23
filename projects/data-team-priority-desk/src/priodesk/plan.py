"""Ranks requests and fits them into two weeks of four people."""
from .requests import TEAM

FIX = {
    "watch": ("Dashboard", "A number someone keeps checking before deciding."),
    "repeat": ("Automated workflow", "The same steps every time, so a person should not do them."),
    "text": ("AI tool, person checks", "Free text to read and shorten, which a model does well."),
    "question": ("One-off analysis", "Answer it once. Build nothing until it is asked again."),
}
CAN_DO = {"analyst": ("analyst",), "engineer": ("engineer", "senior engineer"), "senior engineer": ("senior engineer",)}


def urgency(due_days: int) -> float:
    return 1.5 if due_days <= 14 else 1.2 if due_days <= 30 else 1.0


def score(r: dict) -> int:
    return round(r["value_usd"] * urgency(r["due_days"]) / r["effort_days"] / 1000)


def fix_for(r: dict) -> dict:
    kind, why = FIX[r["shape"]]
    guard = ""
    if r["learner_level"]:
        guard = "Touches individual learners. Names and results stay in the warehouse; only account totals go to a model."
    return {"kind": kind, "why": why, "guardrail": guard}


def plan(requests: list[dict], pinned: list[str]) -> dict:
    free = {p["name"]: p["days"] for p in TEAM}
    order = sorted(requests, key=lambda r: (r["id"] not in pinned, -score(r), r["id"]))
    placed: list[dict] = []
    out = []
    for r in order:
        people = [p for p in TEAM if p["role"] in CAN_DO[r["skill"]] and free[p["name"]] >= r["effort_days"]]
        item = {**r, "score": score(r), "fix": fix_for(r), "pinned": r["id"] in pinned}
        undecided = not r["decision"] and not item["pinned"]
        if people and not undecided:
            who = max(people, key=lambda p: free[p["name"]])["name"]
            free[who] -= r["effort_days"]
            placed.append({**item, "owner": who})
            out.append({**item, "owner": who, "status": "this sprint"})
            continue
        fits_anyone = any(p["days"] >= r["effort_days"] for p in TEAM if p["role"] in CAN_DO[r["skill"]])
        if undecided:
            why = "No decision named. Ask what it will change before anyone builds it."
        elif not fits_anyone:
            why = f"Needs {r['effort_days']} days, more than one person has in a sprint. Split it first."
        else:
            ahead = [p["id"] for p in placed if p["skill"] == r["skill"]]
            why = f"Needs {r['effort_days']} {r['skill']} days; the time went to {', '.join(ahead) or 'other work'}."
        reply = (f"Not this sprint: \"{r['title']}\". {why} "
                 "We look again in two weeks; tell me if the decision it supports moves earlier.")
        out.append({**item, "owner": "", "status": "not now", "why_not": why, "reply": reply})
    team = [{**p, "used": p["days"] - free[p["name"]]} for p in TEAM]
    by_team: dict[str, int] = {}
    for p in placed:
        by_team[p["team"]] = by_team.get(p["team"], 0) + p["effort_days"]
    return {"items": sorted(out, key=lambda i: (i["status"] != "this sprint", -i["score"], i["id"])),
            "team": team, "days_by_team": by_team}
