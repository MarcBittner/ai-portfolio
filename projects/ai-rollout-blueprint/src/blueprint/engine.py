"""Every wave, flag and sentence of the plan comes from these rules; no model is called."""

from .data import WORKFLOWS

EDITABLE = {"stance", "data_ready", "owner", "metric"}
STANCES = ("champion", "neutral", "blocker")
ACTIONS = {
    "craft": "Run a blind review: the director scores AI and human routes without knowing which is which, and writes the bar.",
    "legal": "Put legal in the room in week 1 and agree which claims and lines a person must check.",
    "quality": "Agree ten real pieces as the quality test before anything is switched over.",
    "data": "Name the data owner and agree one export they can produce today.",
    "volume": "Give the team the pipeline first and publish their before and after.",
    "visibility": "Agree a small visible win elsewhere to report upward while the film waits.",
}
GATES = {1: "Team lead samples 1 in 10", 2: "Team lead approves each batch", 3: "Named person and legal approve each piece"}


def value(w):
    return round(w["hours"] * w["repeat"] / 5, 1)


def apply(changes):
    rows = [dict(w) for w in WORKFLOWS]
    by_id = {w["id"]: w for w in rows}
    for wid, change in changes.items():
        if wid not in by_id:
            raise ValueError(f"unknown workflow: {wid}")
        for key, val in change.items():
            if key not in EDITABLE:
                raise ValueError(f"{wid}: cannot change {key}")
            if key == "stance" and val not in STANCES:
                raise ValueError(f"{wid}: stance must be champion, neutral or blocker")
            if key != "stance" and not isinstance(val, bool):
                raise ValueError(f"{wid}: {key} must be true or false")
            by_id[wid][key] = val
    return rows


def stuck(w):
    return w["pilot_weeks"] >= 8 and not (w["owner"] and w["metric"])


def wave(w):
    """Returns (wave, reason). Risk and resistance outrank hours saved."""
    if w["risk"] >= 4:
        return 3, "High brand and legal risk: start after the review habit exists."
    if w["repeat"] <= 2:
        return 3, "Rarely repeated: little to learn from and little to save."
    if not w["data_ready"]:
        return 2, "Its inputs are not ready: prepare them during wave 1."
    if w["stance"] == "blocker":
        return 2, f"{w['who']} is against it: win the argument before the rollout."
    if value(w) >= 20:
        return 1, "Repeated often, low enough risk, inputs ready."
    return 2, "Sound, but too small to prove the case first."


def plan(changes=None, ask="film"):
    rows = apply(changes or {})
    if ask not in {w["id"] for w in rows}:
        raise ValueError(f"unknown workflow: {ask}")
    for w in rows:
        w["value"] = value(w)
        w["wave"], w["reason"] = wave(w)
        w["stuck"] = stuck(w)
        w["gate"] = GATES[3 if w["risk"] >= 4 else 2 if w["risk"] >= 3 else 1]
        w["action"] = ACTIONS[w["worry"]] if w["stance"] != "champion" else ""
    rows.sort(key=lambda w: (w["wave"], -w["value"]))
    total = sum(w["value"] for w in rows)
    waves = []
    done = []
    for n, weeks in ((1, "Weeks 1 to 6"), (2, "Weeks 7 to 14"), (3, "Weeks 15 on")):
        here = [w for w in rows if w["wave"] == n]
        done += here
        waves.append({"wave": n, "weeks": weeks, "ids": [w["id"] for w in here],
                      "breadth": len({w["team"] for w in done}), "depth": round(100 * sum(w["value"] for w in done) / total)})
    asked = next(w for w in rows if w["id"] == ask)
    if asked["wave"] == 1:
        pushback = f"Agreed: {asked['name']} can lead. {asked['reason']}"
    else:
        lead = next((w for w in rows if w["wave"] == 1), None)
        pushback = f"Not first: {asked['name']}. {asked['reason']}" + (f" Start with {lead['name']} instead." if lead else "")
    first = next((w for w in rows if w["wave"] == 1), None)
    time_to_value = f"Week 4: first read of {first['measure']}." if first else "No date: nothing can start yet. Clear one blocker or prepare one set of inputs."
    open_items = []
    for w in rows:
        if w["stuck"]:
            missing = " or ".join(x for x, ok in (("an owner", w["owner"]), ("a success number", w["metric"])) if not ok)
            open_items.append(f"{w['name']}: pilot running {w['pilot_weeks']} weeks without {missing}")
    feedback = [{"gap": w["gap"], "workflow": w["name"], "hours": w["hours"]} for w in sorted(rows, key=lambda w: -w["hours"])]
    return {"client": "Harbor Lane Drinks", "teams": len({w["team"] for w in rows}), "workflows": rows, "waves": waves,
            "pushback": pushback, "time_to_value": time_to_value, "open": open_items, "feedback": feedback}


def blueprint(changes, ask, approver):
    approver = " ".join(approver.split())
    if not approver:
        raise ValueError("approver: type the name of the person who signs this off")
    p = plan(changes, ask)
    if p["open"]:
        raise ValueError("Not sent. Decide these first: " + "; ".join(p["open"]))
    names = {w["id"]: w for w in p["workflows"]}
    out = [f"# AI rollout blueprint: {p['client']} (invented)", "", f"Signed off by: {approver}", "",
           f"First proof: {p['time_to_value']}", f"On the client's ask: {p['pushback']}"]
    for wv in p["waves"]:
        out += ["", f"## Wave {wv['wave']}, {wv['weeks'].lower()}"]
        for wid in wv["ids"]:
            w = names[wid]
            out.append(f"- {w['name']} ({w['team']}): measure {w['measure']}. Review: {w['gate'].lower()}.")
            if w["action"]:
                out.append(f"  - {w['who']}: {w['action']}")
        if not wv["ids"]:
            out.append("- Nothing in this wave.")
    out += ["", "## Back to the product team"] + [f"- {f['gap']} ({f['workflow']}, {f['hours']} hours a week)" for f in p["feedback"][:4]]
    return "\n".join(out) + "\n"
