"""Plain rules: no model is called, so the same notes always give the same answer."""

import re

from .data import CHECKS, USE_CASES

WEEKS_PER_MONTH = 4.3
NUM = r"(\d+(?:\.\d+)?)"
PER_ITEM = re.compile(NUM + r"\s*hours?\s+(?:per|a|an|each|for each)\s+(deal|loan|file|update|report)", re.I)
VOLUME = re.compile(NUM + r"\s+(?:deals?|loans?|files?|updates?|reports?)\s+(?:a|per|each|every)\s+(week|month|quarter)", re.I)
PER_TIME = re.compile(NUM + r"\s*hours?\s+(?:a|per|each|every)\s+(week|month|quarter)", re.I)
MONTHLY = {"week": WEEKS_PER_MONTH, "month": 1.0, "quarter": 1 / 3}


def hours_a_month(text: str) -> tuple[float | None, list[str]]:
    """Hours a month stated in a note, or the questions that are still open."""
    m = PER_TIME.search(text)
    if m:
        return round(float(m[1]) * MONTHLY[m[2].lower()], 1), []
    each, volume = PER_ITEM.search(text), VOLUME.search(text)
    if each and volume:
        return round(float(each[1]) * float(volume[1]) * MONTHLY[volume[2].lower()], 1), []
    ask = []
    if not each:
        ask.append("How many hours does one take today?")
    if not volume:
        ask.append("How many are there in a normal week or month?")
    return None, ask


def statement(note: dict) -> dict:
    key = next((k for k, u in USE_CASES.items() if re.search(u["words"], note["text"], re.I)), None)
    out = {"who": note["who"], "case": key, "hours": None, "testable": False, "ask": []}
    if key is None:
        out["ask"] = ["Which task, on which documents, do you mean?"]
        out["problem"] = "No known task in this note."
        return out
    case = USE_CASES[key]
    hours, ask = hours_a_month(note["text"])
    if hours is None:
        out["ask"] = ask
        out["problem"] = f"{case['name']}: not testable yet."
        return out
    out.update(hours=hours, testable=True)
    out["problem"] = (
        f"{case['name']} takes about {hours:g} hours a month. It is solved if, on 20 past cases, "
        "the assisted way takes at most half the time and makes no more errors than the hand way."
    )
    return out


def roadmap(statements: list[dict]) -> list[dict]:
    hours: dict[str, float] = {}
    for s in statements:
        if s["testable"]:
            hours[s["case"]] = hours.get(s["case"], 0) + s["hours"]
    rows = []
    for key, total in hours.items():
        case = USE_CASES[key]
        saved = round(total * case["fit"] * 0.5, 1)
        score = round(saved * case["readiness"] / case["weeks"], 1)
        verdict = "build first" if case["readiness"] >= 3 else "fix the data first"
        rows.append({"key": key, "name": case["name"], "hours": round(total, 1), "saved": saved,
                     "readiness": case["readiness"], "weeks": case["weeks"], "score": score, "verdict": verdict})
    rows.sort(key=lambda r: (r["verdict"] != "build first", -r["score"]))
    for r in rows[1:]:
        if r["verdict"] == "build first":
            r["verdict"] = "next"
    return rows


def discover(notes: list[dict]) -> dict:
    statements = [statement(n) for n in notes if n["text"].strip()]
    return {"statements": statements, "roadmap": roadmap(statements)}


def brief(key: str, hours: float) -> dict:
    case = USE_CASES[key]
    return {
        "title": case["name"],
        "problem": f"The team spends about {hours:g} hours a month on this by hand.",
        "ai": case["ai"],
        "person": case["person"],
        "data": case["data"],
        "metrics": [
            f"Time per {case['unit']}: at most half of the measured time today",
            "Errors on 20 past cases: no more than the hand way",
            "Use: at least 3 of every 4 new cases go through it by week 8",
        ],
        "plan": [
            "Weeks 1-3: interviews, process map, baseline, this brief signed",
            f"Weeks 4-{3 + case['weeks']}: build, weekly check with the client on real files",
            "After: go live, measure monthly, pick the next use case",
        ],
        "checks": CHECKS,
    }


def review(key: str, hours: float, done: list[str], time_cut: float, errors_hand: int,
           errors_tool: int, use: float, rows: list[dict]) -> dict:
    """Go-live gate, the three metrics, the next step and the text for the executive meeting."""
    blockers = [text for k, text in CHECKS.items() if k not in done]
    missed = []
    if time_cut < 50:
        missed.append(f"time fell {time_cut:g}%, the target is 50%")
    if errors_tool > errors_hand:
        missed.append(f"{errors_tool} errors against {errors_hand} by hand")
    if use < 75:
        missed.append(f"used on {use:g}% of cases, the target is 75%")
    after = [r for r in rows if r["key"] != key]
    if blockers:
        decision = "Do not go live yet"
    elif missed:
        decision = "Stay on this use case"
    else:
        decision = "Expand" if after else "Keep running and look for the next use case"
    name = USE_CASES[key]["name"]
    saved = round(hours * time_cut / 100 * use / 100, 1)
    lines = [f"{name}: {decision.lower()}.",
             f"Measured: about {saved:g} hours a month returned out of {hours:g}."]
    if blockers:
        lines.append("Open before go-live: " + "; ".join(blockers) + ".")
    if missed:
        lines.append("Missed: " + "; ".join(missed) + ".")
    if decision == "Expand":
        lines.append(f"Proposed next: {after[0]['name']} ({after[0]['hours']:g} hours a month today).")
    lines.append("Decision needed from you: agree this, and name who signs off.")
    return {"decision": decision, "blockers": blockers, "missed": missed, "saved": saved, "readout": "\n".join(lines)}
