"""Remediation tracking: a contain or investigate case opens tickets for the teams that own each fix; closure needs every fix done and a lesson filed against a preventive policy."""

import itertools

from secopsrem import policy, store

_ids = itertools.count(1)
OWNERS = {"endpoint": "Endpoint engineering", "identity": "Identity (Okta, AD)", "business": "Business owner"}
STEPS = {
    "contain": [("endpoint", "Reimage {device} and re-run the EDR scan until clean", 2),
                ("identity", "Reset the password and MFA factors for {owner}; review 30 days of sign-ins", 1),
                ("business", "{dept} lead confirms {owner} regained access and no data left the team", 5)],
    "investigate": [("endpoint", "Review the triage package from {device} and record the finding", 3),
                    ("business", "{dept} lead confirms the activity with {owner}", 5)],
}
LESSON_POLICY = {"persistence": "launchagents", "unsigned": "downloads", "session_new_geo": "encryption", "mfa_fatigue": "encryption"}


def _lesson_target(c: dict) -> str:
    names = [s["signal"] for s in c["signals"]]
    return next((LESSON_POLICY[n] for n in names if n in LESSON_POLICY), "encryption")


def open_for(c: dict) -> tuple[dict | None, str]:
    steps = STEPS.get(c["verdict"])
    if not steps:
        store.bump("refused")
        store.audit("remediation_refused", case=c["id"], why=f"verdict is {c['verdict']}")
        return None, f"refused: the evidence says {c['verdict'].replace('_', ' ')}; there is nothing to remediate"
    existing = next((t for t in store.TICKETS.values() if t["case"] == c["id"]), None)
    if existing:
        return existing, ""
    tid = f"REM-{next(_ids):03d}"
    t = {"id": tid, "case": c["id"], "verdict": c["verdict"], "device": c["device"], "status": "open",
         "steps": [{"n": i, "team": OWNERS[team], "text": text.format(**c), "due_days": days, "done": False} for i, (team, text, days) in enumerate(steps)],
         "lesson_policy": _lesson_target(c), "lesson_filed": False}
    store.TICKETS[tid] = t
    store.bump("tickets")
    store.audit("ticket_opened", id=tid, case=c["id"], teams=len(steps))
    return t, ""


def complete_step(tid: str, n: int) -> tuple[dict | None, str]:
    t = store.TICKETS.get(tid)
    if not t or not 0 <= n < len(t["steps"]):
        return None, "unknown ticket or step"
    t["steps"][n]["done"] = True
    store.audit("step_done", id=tid, step=n, team=t["steps"][n]["team"])
    return t, ""


def file_lesson(tid: str) -> tuple[dict | None, str]:
    t = store.TICKETS.get(tid)
    if not t:
        return None, "unknown ticket"
    sample = next(s for s in policy.SAMPLES if s["id"] == t["lesson_policy"])
    t["lesson_filed"] = True
    t["lesson"] = {"policy": sample["label"], "policy_id": sample["id"],
                   "text": f"Carry forward: roll out '{sample['policy']['name']}' through canary, early, broad so this does not repeat."}
    store.audit("lesson_filed", id=tid, policy=sample["id"])
    return t, ""


def close(tid: str) -> tuple[dict | None, str]:
    t = store.TICKETS.get(tid)
    if not t:
        return None, "unknown ticket"
    open_steps = [s for s in t["steps"] if not s["done"]]
    why = f"{len(open_steps)} fix(es) still open ({', '.join(s['team'] for s in open_steps)})" if open_steps else "" if t["lesson_filed"] else "no lesson filed against a preventive policy"
    if why:
        store.bump("refused")
        store.audit("close_refused", id=tid, why=why)
        return None, f"refused: {why}"
    t["status"] = "closed"
    store.bump("closed")
    store.audit("ticket_closed", id=tid)
    return t, ""
