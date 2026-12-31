"""Pre-screen, rules assistant, scoring and matching. Code decides; no model is called."""

import re

from prizedesk.data import CRITERIA, MENTORS, RULES

STOP = set("a an the is are do does can i we our my to of for in on at be what how it and or with this that who".split())  # noqa: SIM905


def sentences(text: str) -> list[str]:
    return [s for s in re.split(r"(?<=[.!?])\s+", text.strip()) if s]


def quote(text: str, pattern: str) -> str:
    return next((s for s in sentences(text) if re.search(pattern, s, re.IGNORECASE)), "")


def screen(sub: dict) -> list[dict]:
    text, words = sub["summary"], len(sub["summary"].split())

    def row(rule, state, note, found=""):
        return {"rule": rule, "title": next(t for i, t, _, _ in RULES if i == rule), "state": state,
                "note": note, "quote": found}

    def claim(rule, value, ok, unit, pattern):
        found = quote(text, pattern)
        if not ok:
            return row(rule, "fail", f"Form says {value:g} {unit}.", found)
        said = [float(n.replace(",", "")) for n in re.findall(r"(\d[\d,]*(?:\.\d+)?)[\s-]*" + pattern, text, re.IGNORECASE)]
        if value not in said:
            return row(rule, "check", f"Form says {value:g} {unit}; the summary does not show that figure.", found)
        return row(rule, "pass", f"{value:g} {unit}, and the summary says the same.", found)

    return [
        row("R1", "pass" if sub["members"] >= 2 and sub["lead"].strip() else "fail",
            f"{sub['members']} people, lead: {sub['lead'].strip() or 'none'}."),
        claim("R2", sub["litres"], sub["litres"] >= 100, "litres a day", r"litres?"),
        claim("R3", sub["kwh"], sub["kwh"] <= 2.0, "kWh a litre", r"kwh"),
        claim("R4", sub["days"], sub["days"] >= 30, "days", r"days?\b"),
        row("R5", "pass" if 60 <= words <= 400 else "fail", f"{words} words."),
    ]


def ask(question: str) -> dict:
    asked = {w for w in re.findall(r"[a-z]+", question.lower()) if w not in STOP}
    scored = sorted(((len(asked & set(keys.split())), rid, title, text) for rid, title, text, keys in RULES),
                    key=lambda r: -r[0])
    best = scored[0]
    if best[0] < 1 or best[0] == scored[1][0]:
        return {"answered": False, "text": "The rules do not settle this. It goes to a staff member."}
    return {"answered": True, "rule": best[1], "title": best[2], "text": best[3]}


def suggest(summary: str) -> list[dict]:
    out = []
    for key, label, words in CRITERIA:
        pattern = "|".join(re.escape(w) for w in words)
        found = [s for s in sentences(summary) if re.search(pattern, s, re.IGNORECASE)]
        out.append({"key": key, "label": label, "score": min(5, 1 + len(found)), "evidence": found[:2]})
    return out


def check_score(sub: dict, scores: dict, note: str) -> str:
    suggested = {s["key"]: s["score"] for s in suggest(sub["summary"])}
    far = [k for k in suggested if abs(scores[k] - suggested[k]) >= 2]
    if far and len(note.strip()) < 15:
        return f"Your score differs by 2 or more on {', '.join(far)}. Write a note of at least 15 characters."
    return ""


def match(sub: dict) -> list[dict]:
    rows = []
    for name, topics, open_slots, ties in MENTORS:
        shared = sorted(set(topics) & set(sub["topics"]))
        blocked = ""
        if sub["team"] in ties:
            blocked = "Tied to this team, so cannot mentor it."
        elif not open_slots:
            blocked = "No open place."
        elif not shared:
            blocked = "No shared topic."
        rows.append({"name": name, "shared": shared, "open": open_slots, "blocked": blocked})
    return sorted(rows, key=lambda r: (bool(r["blocked"]), -len(r["shared"]), -r["open"], r["name"]))
