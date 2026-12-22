"""Coverage, approval gate, effectiveness calls and roadmap ranking. No model involved."""
from .data import CAPABILITIES, EMPLOYERS, PORTFOLIO
from .discovery import by_rules

DECISIONS = {"adapt": "Adapt existing", "develop": "Develop new", "out": "Not in scope"}


def coverage(req: dict) -> dict:
    same = [p for p in PORTFOLIO if p[0] == req["capability"]]
    fit = [p for p in same if req["population"] in p[1] and p[2] >= req["level"]]
    if fit:
        return {"status": "Covered", "experience": max(fit, key=lambda p: p[7])[3], "why": "Right group and level"}
    if not same:
        return {"status": "Develop", "experience": "", "why": "Nothing in the portfolio teaches this"}
    near = max(same, key=lambda p: (req["population"] in p[1], p[2], p[7]))
    why = "Built for another group" if req["population"] not in near[1] else "Stops below the level needed"
    return {"status": "Adapt", "experience": near[3], "why": why}


def blockers(rows: list[dict]) -> list[str]:
    out = []
    if not any(r.get("decision") != "out" for r in rows):
        out.append("Nothing is in scope")
    for r in rows:
        if r.get("decision") == "out":
            continue
        where = f"Note {r['note']}"
        if coverage(r)["status"] != "Covered" and r.get("decision") not in ("adapt", "develop"):
            out.append(f"{where}: decide how to close the gap")
        elif r.get("decision") == "adapt" and not coverage(r)["experience"]:
            out.append(f"{where}: there is nothing to adapt, choose Develop new")
        if not r.get("measure", "").strip():
            out.append(f"{where}: add a success measure")
    return out


def effectiveness(p: tuple) -> dict:
    _, _, _, title, enrolled, completed, gain, used, rating = p
    if used < 20 and gain < 8:
        call, why = "Retire", "Little skill gain and rarely used on the job"
    elif used < 35 and completed >= 70:
        call, why = "Improve", "People finish it but do not use it on the job"
    elif used < 35:
        call, why = "Improve", "Low use on the job"
    else:
        call, why = "Keep", "Skills are being used on the job"
    return {"title": title, "enrolled": enrolled, "completed": completed, "gain": gain, "used": used,
            "rating": rating, "call": call, "why": why}


def demand() -> dict:
    """How many of the employers' discovery notes ask for each capability."""
    count = {c: 0 for c in CAPABILITIES}
    for _, _, notes in EMPLOYERS.values():
        for cap in {r["capability"] for r in by_rules(notes)[0]}:
            count[cap] += 1
    return count


def roadmap(weights: dict) -> list[dict]:
    """Work items scored 0-100 from demand, differentiation, commercial value and weak evidence."""
    asked = demand()
    items = []
    for cap, (name, _, rivals, value, _, _) in CAPABILITIES.items():
        offered = [effectiveness(p) for p in PORTFOLIO if p[0] == cap]
        populations = {pop for p in PORTFOLIO if p[0] == cap for pop in p[1]}
        needed = {r["population"] for _, _, notes in EMPLOYERS.values()
                  for r in by_rules(notes)[0] if r["capability"] == cap}
        kept = any(o["call"] == "Keep" for o in offered)
        work = []
        if not offered:
            work.append((f"Develop: {name}", asked[cap], 1.0))
        elif needed - populations:
            work.append((f"Adapt: {name} for more groups", asked[cap], 0.6))
        for o in offered:
            if o["call"] == "Keep":
                continue
            # A retired course with a working sibling frees budget but answers no employer need.
            call = "Replace" if o["call"] == "Retire" and not kept else o["call"]
            work.append((f"{call}: {o['title']}", 0 if call == "Retire" else asked[cap], 0.8))
        for action, employers, weakness in work:
            parts = {"demand": employers / len(EMPLOYERS), "edge": (5 - rivals) / 5,
                     "value": value / 5, "evidence": weakness}
            score = round(100 * sum(weights[k] * parts[k] for k in parts) / (sum(weights.values()) or 1))
            items.append({"action": action, "score": score, "employers": asked[cap], "rivals": rivals, "value": value})
    return sorted(items, key=lambda i: (-i["score"], i["action"]))
