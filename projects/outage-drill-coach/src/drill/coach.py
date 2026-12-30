"""Turns one attempt into feedback on five habits, and several attempts into a session plan. Rules only: it looks for named things, it does not judge prose."""

import re

from .scenarios import SCENARIOS

PREVENT = ("alert", "monitor", "test", "limit", "rotate", "backoff", "canary", "review", "runbook", "timeout", "budget", "drill", "expir", "rollout", "check")

HABITS = {
    "impact": "Size the impact first",
    "evidence": "Gather the evidence before deciding",
    "cause": "Name a cause the evidence supports",
    "action": "Stop the harm safely",
    "writeup": "Write it up so it does not recur",
}

DRILLS = {
    "impact": "Open every drill by saying who is hurt, how badly and since when, before touching anything.",
    "evidence": "For each theory, say out loud which check would prove it wrong, then run that one.",
    "cause": "Write the chain 'change, mechanism, symptom' and point at one observation for each link.",
    "action": "For each fix, ask: can I undo it, and could it make things worse? Pick the reversible one first.",
    "writeup": "Practise three sentences: what broke, how we know, what changes. Every change needs a signal or a limit.",
}


def budget(slo: float, error_rate: float) -> dict:
    burn = error_rate / (100 - slo)
    return {"burn": round(burn, 1), "hours_to_empty": round(30 * 24 / burn, 1) if burn else None}


def _has(text: str, words) -> bool:
    return any(re.search(r"\b" + re.escape(w), text.lower()) for w in words)


def review(scenario: str, checked: list[str], cause: str, action: str, known: str, change: str) -> dict:
    s = SCENARIOS[scenario]
    by_id = {c["id"]: c for c in s["checks"]}
    checked = [c for c in dict.fromkeys(checked) if c in by_id]
    missed = [c["label"] for c in s["checks"] if c["key"] and c["id"] not in checked]
    extra = [c["label"] for c in s["checks"] if not c["key"] and c["id"] in checked]
    marks = []

    def mark(habit, good, note):
        marks.append({"habit": habit, "title": HABITS[habit], "good": good, "note": note})

    first = checked[0] if checked else None
    mark("impact", first == "impact", "You sized the impact before anything else." if first == "impact" else "Look at who is affected first; it decides how fast and how bold to be.")
    note = "You saw every observation that carries the diagnosis." if not missed else "Not looked at: " + "; ".join(missed) + "."
    if extra:
        note += " These cost time and told you nothing here: " + "; ".join(extra) + "."
    mark("evidence", not missed, note)
    right = cause == s["cause"]
    seen = any(by_id[c]["key"] and c != "impact" for c in checked)
    mark("cause", right and seen, "Right, and you had looked at evidence for it." if right and seen else "Right answer, but nothing you checked showed it. In a real incident that is a guess." if right else "The evidence points to: " + s["causes"][s["cause"]] + ".")
    mark("action", action == s["action"], ("Good choice. " if action == s["action"] else "Safer: " + s["actions"][s["action"]] + ". ") + s["why_action"])
    cites, fixes = _has(known, s["terms"]), _has(change, PREVENT)
    if cites and fixes:
        note = "Your note names the evidence and a concrete change."
    else:
        gaps = ([] if cites else ["'How we know' should name what you saw, such as a number, component or change."]) + ([] if fixes else ["'What changes' should name an alert, limit, test or rollout step."])
        note = " ".join(gaps)
    mark("writeup", cites and fixes, note)

    score = sum(m["good"] for m in marks)
    weakest = next((m["habit"] for m in marks if not m["good"]), None)
    return {
        "score": score,
        "of": len(marks),
        "minutes": sum(by_id[c]["minutes"] for c in checked),
        "marks": marks,
        "next_drill": DRILLS[weakest] if weakest else "All five habits shown. Next time, say your reasoning aloud as you go, as you would in an interview.",
        "prevention": s["prevention"],
    }


def plan(attempts: list[dict]) -> dict:
    """attempts: [{"scenario": id, "missed": [habit, ...]}]"""
    count = {h: sum(h in a["missed"] for a in attempts) for h in HABITS}
    weak = sorted((h for h in HABITS if count[h]), key=lambda h: -count[h])[:2]
    n = len(attempts)
    lines = [f"Session notes after {n} drill{'s' if n != 1 else ''} ({', '.join(SCENARIOS[a['scenario']]['title'] for a in attempts)})."]
    lines.append("Strong: " + (", ".join(HABITS[h].lower() for h in HABITS if not count[h]) or "nothing consistent yet") + ".")
    for h in weak:
        lines.append(f"Work on: {HABITS[h].lower()} (missed {count[h]} of {n}). {DRILLS[h]}")
    if not weak:
        lines.append("Next session: a mock interview where you narrate one drill from alert to prevention.")
    return {"text": "\n".join(lines)}
