"""Call notes to a scoped first build. Fixed rules, no model: every figure comes from a note line or from RATES."""
from __future__ import annotations

import math
import re

LANES = {"auto": "Software does it", "approve": "Software drafts, a person approves", "person": "Stays with a person"}
# Planning assumptions, shown on the page. saved = share of today's time that goes away.
RATES = {"auto": {"saved": 0.8, "days": 4}, "approve": {"saved": 0.6, "days": 6}, "person": {"saved": 0.0, "days": 0}}
FIXED_DAYS = {"Sit with the people who do the work": 3, "Test set from past cases, logs and error alerts": 3,
              "Handover and written notes": 2}
SYSTEM_DAYS = 2
BUILD_DAYS_A_WEEK = 4
PER_MONTH = {"day": 21.0, "week": 52 / 12, "month": 1.0}

PERSON = r"decides?|negotiates?|complaints?|disputes?|hires?|fires?|diagnos\w*|argues?"
APPROVE = (r"pays?|refunds?|sends?|emails? (?:the|a|each)|approves?|quotes?|orders?|cancels?|submits?|bills?|calls?|chases?"
           r"|invoices? (?:the|a|each)")
ACTION = (r"types?|enters?|copies|copy|checks?|reads?|answers?|matches|match|reconciles?|builds?|schedules?|files?|"
          r"reviews?|writes?|prepares?|updates?|looks? up|assigns?|" + APPROVE + "|" + PERSON)
SYSTEMS = {"email": r"e-?mails?|inbox", "spreadsheet": r"spreadsheet|excel|sheet", "accounting package": r"accounting|quickbooks|ledger",
           "job system": r"job system|ticket(?:ing)? system|work orders?", "warehouse system": r"warehouse system|\bwms\b|stock system",
           "insurer portals": r"portals?", "patient records": r"patient record|practice software", "phone": r"\bphone\b|voicemail"}
SENSITIVE = r"patient|health|card number|bank|salary|social security|tenant"
MAX_NOTES, MAX_LINES = 6000, 60


class NotesError(ValueError):
    pass


def _find(pattern: str, text: str) -> re.Match | None:
    return re.search(r"\b(?:" + pattern + r")\b", text, re.I)


def read_line(n: int, text: str) -> dict | None:
    """A line is a task when it names an amount of work and something done."""
    total = re.search(r"(\d+(?:\.\d+)?)\s*hours?\s+(?:a|per|each|every)\s+(day|week|month)", text, re.I)
    rest = text if not total else text[: total.start()] + text[total.end():]
    volume = re.search(r"(\d+(?:\.\d+)?)(?:\s+[a-z-]+){0,3}?\s+(?:a|per|each|every)\s+(day|week|month)\b", rest, re.I)
    minutes = re.search(r"(\d+(?:\.\d+)?)\s*(?:minutes?|mins?)\b", rest, re.I)
    action = _find(ACTION, text)
    if not action or not (volume or minutes or total or re.match(r"\s*[A-Z][a-z]+\s+[a-z]+s\b", text)):
        return None
    # "orders" and "bills" are often nouns: only the first verb, or one joined by and/then, counts.
    then = re.search(r"\b(?:and|then)\s+(" + APPROVE + r")\b", text, re.I)
    person = _find(PERSON, text)
    approve = _find(APPROVE, action[0]) or (then and [then[1]])
    lane, why = (("person", person[0]) if person else ("approve", approve[0]) if approve else ("auto", action[0]))
    return {"line": n, "text": text, "lane": lane, "why": why.lower(),
            "volume": round(float(volume[1]) * PER_MONTH[volume[2].lower()], 1) if volume else None,
            "minutes": float(minutes[1]) if minutes else None,
            "hours_given": round(float(total[1]) * PER_MONTH[total[2].lower()], 1) if total else None}


def analyse(notes: str, answers: dict | None = None, chosen: list[int] | None = None, people: int = 1) -> dict:
    if not isinstance(notes, str) or len(notes.strip()) < 30:
        raise NotesError("notes: too short. Write one line for each thing the client's people do.")
    if len(notes) > MAX_NOTES:
        raise NotesError(f"notes: longer than {MAX_NOTES} characters.")
    lines = [t.strip(" -*\t") for t in notes.splitlines()]
    lines = [t for t in lines if t]
    if len(lines) > MAX_LINES:
        raise NotesError(f"notes: more than {MAX_LINES} lines.")
    answers = answers or {}
    tasks = [t for i, text in enumerate(lines, 1) if (t := read_line(i, text))]
    if not tasks:
        raise NotesError("notes: no task found. Say who does what, how often and how long it takes.")
    for t in tasks:
        a = answers.get(str(t["line"])) or {}
        t["answered"] = sorted(k for k in ("volume", "minutes", "lane") if a.get(k) is not None)
        for k in t["answered"]:
            t[k] = a[k]
        if t["hours_given"] is not None and not {"volume", "minutes"} & set(t["answered"]):
            hours = t["hours_given"]
        elif t["volume"] is not None and t["minutes"] is not None:
            hours = round(t["volume"] * t["minutes"] / 60, 1)
        else:
            hours = None
        t["hours"] = hours
        t["saved"] = None if hours is None else round(hours * RATES[t["lane"]]["saved"], 1)

    ranked = sorted((t for t in tasks if t["saved"]), key=lambda t: -t["saved"])
    buildable = {t["line"] for t in tasks if t["lane"] != "person"}
    suggested = [t["line"] for t in ranked[:2]]
    picked = sorted(buildable & set(suggested if chosen is None else chosen))
    scope = [t for t in tasks if t["line"] in picked]

    joined = "\n".join(lines)
    systems = [name for name, pat in SYSTEMS.items() if any(re.search(pat, t["text"], re.I) for t in scope)]
    parts = [{"what": f"Build line {t['line']}: {LANES[t['lane']].lower()}", "days": RATES[t["lane"]]["days"]} for t in scope]
    parts += [{"what": f"Connect the {s}", "days": SYSTEM_DAYS} for s in systems]
    parts += [{"what": k, "days": v} for k, v in FIXED_DAYS.items()]
    days = sum(p["days"] for p in parts) if scope else 0
    weeks = math.ceil(days / (BUILD_DAYS_A_WEEK * people)) if scope else 0

    questions, assumptions = [], []
    for t in tasks:
        if t["hours"] is None:
            missing = [w for k, w in (("volume", "how often a month"), ("minutes", "how many minutes each"))
                       if t[k] is None]
            questions.append({"line": t["line"], "ask": f"Line {t['line']}: {' and '.join(missing)}?",
                              "blocks": t["line"] in picked})
    if not _find(r"goal|success|wants?|needs?|hopes?", joined):
        assumptions.append("No target was stated. Ask what result would make this worth paying for.")
    if not _find(r"examples?|history|past|records? of|export", joined):
        assumptions.append("No past cases were offered. The tests need about 50 real ones.")
    if _find(SENSITIVE, joined):
        assumptions.append("Personal or money data is involved. Agree what may leave the client's systems.")

    tests = []
    for t in scope:
        if t["lane"] == "approve":
            tests.append(f"Line {t['line']}: nothing is sent or paid without a named person's approval, shown by the log.")
        tests.append(f"Line {t['line']}: on 50 past cases the result matches what a person did in at least 45, "
                     "and each of the others is listed.")

    blockers = [q["ask"] for q in questions if q["blocks"]]
    if not scope:
        blockers.append("No task is in the first build.")
    return {"lines": lines, "tasks": tasks, "suggested": suggested, "chosen": picked, "systems": systems,
            "parts": parts if scope else [], "days": days, "weeks": weeks, "people": people,
            "hours_today": round(sum(t["hours"] or 0 for t in tasks), 1),
            "hours_saved": round(sum(t["saved"] or 0 for t in scope), 1),
            "questions": questions, "assumptions": assumptions, "tests": tests, "blockers": blockers,
            "rates": RATES, "lanes": LANES}


def statement(r: dict, client: str, approver: str) -> str:
    scope = [t for t in r["tasks"] if t["line"] in r["chosen"]]
    out = [f"# Scope of work: first build for {client}", "", f"Approved by {approver}. Made-up demonstration data.", "",
           "## What gets built"]
    out += [f"- {LANES[t['lane']]}: \"{t['text']}\" (call notes line {t['line']})" for t in scope]
    out += ["", "## What it should save",
            f"About {r['hours_saved']} of {r['hours_today']} hours of work a month. A planning estimate, to be measured.",
            "", "## Plan", f"{r['days']} build days, {r['weeks']} week(s) with {r['people']} engineer(s)."]
    out += [f"- {p['what']}: {p['days']} days" for p in r["parts"]]
    out += ["", "## Done means"] + [f"- {x}" for x in r["tests"]]
    out += ["", "## Not in this build"]
    out += [f"- \"{t['text']}\"" for t in r["tasks"] if t["line"] not in r["chosen"]] or ["- Nothing left out."]
    open_items = [q["ask"] for q in r["questions"]] + r["assumptions"]
    out += ["", "## Still open"] + ([f"- {x}" for x in open_items] or ["- Nothing."])
    return "\n".join(out) + "\n"
