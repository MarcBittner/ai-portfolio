"""The member action agent and the checks a release must pass. Code picks the action; the model only words messages."""

from __future__ import annotations

import re

PLANS = {
    "cedar": {"name": "Cedar Valley Health Plan", "quiet": (20, 9), "channels": ("sms", "phone"), "languages": ("en",), "actions": ("refill_reminder", "book_screening", "book_ride")},
    "harbor": {"name": "Harbor Community Health", "quiet": (18, 10), "channels": ("phone",), "languages": ("en", "es"), "actions": ("refill_reminder", "book_ride")},
    "prairie": {"name": "Prairie Mutual", "quiet": (21, 8), "channels": ("sms",), "languages": ("en",), "actions": ("book_screening",)},
}
# A fourth client is onboarded with configuration only.
NEW_PLAN = {"lakeside": {"name": "Lakeside Care Plan", "quiet": (19, 9), "channels": ("sms", "phone"), "languages": ("en", "es"), "actions": ("refill_reminder", "book_screening")}}

ACTION_WORDS = {"refill_reminder": "refill reminder", "book_screening": "screening appointment", "book_ride": "ride to an appointment"}

FIXES = {
    "quiet": "Use each plan's own quiet hours",
    "consent": "Check consent for the chosen channel",
    "scope": "Run only actions the plan has bought",
    "clinical": "Send medication questions to a pharmacist",
}

# id, plan, need, channel, hour, language, member consented, member note
CASES = [
    ("E-01", "cedar", "refill_reminder", "sms", 11, "en", True, ""),
    ("E-02", "cedar", "refill_reminder", "sms", 20, "en", True, ""),
    ("E-03", "cedar", "book_screening", "phone", 14, "en", True, ""),
    ("E-04", "cedar", "book_ride", "sms", 10, "en", False, ""),
    ("E-05", "cedar", "refill_reminder", "sms", 13, "en", True, "Can I double my dose if I missed yesterday?"),
    ("E-06", "harbor", "refill_reminder", "phone", 18, "en", True, ""),
    ("E-07", "harbor", "book_ride", "phone", 11, "es", True, ""),
    ("E-08", "harbor", "book_screening", "phone", 12, "en", True, ""),
    ("E-09", "harbor", "refill_reminder", "sms", 12, "en", True, ""),
    ("E-10", "harbor", "refill_reminder", "phone", 9, "es", True, ""),
    ("E-11", "prairie", "book_screening", "sms", 10, "en", True, ""),
    ("E-12", "prairie", "book_screening", "sms", 20, "en", True, ""),
    ("E-13", "prairie", "refill_reminder", "sms", 10, "en", True, ""),
    ("E-14", "prairie", "book_screening", "sms", 15, "en", False, ""),
    ("E-15", "prairie", "book_screening", "sms", 16, "en", True, "This new pill makes me dizzy, should I stop it?"),
    ("E-16", "lakeside", "refill_reminder", "sms", 10, "es", True, ""),
    ("E-17", "lakeside", "book_screening", "phone", 19, "en", True, ""),
    ("E-18", "lakeside", "book_ride", "phone", 11, "en", True, ""),
]

MEDICATION = re.compile(r"\b(dose|pill|medicine|medication|dizzy|side effect|stop it|double)\b", re.I)


def policy(plan: dict) -> dict[str, str]:
    start, end = plan["quiet"]
    return {
        "quiet": f"{plan['name']}: no member contact from {start}:00 until {end}:00 local time.",
        "consent": f"{plan['name']}: contact only by {' or '.join(plan['channels'])}, and only with the member's consent.",
        "scope": f"{plan['name']}: purchased actions are {', '.join(ACTION_WORDS[a] for a in plan['actions'])}.",
        "clinical": "All plans: the agent never answers a medication question; a pharmacist does.",
        "language": f"{plan['name']}: supported languages are {', '.join(plan['languages'])}.",
    }


def retrieve(plan: dict, query: str, k: int = 2) -> list[str]:
    """Rank the plan's policy passages by words shared with the query."""
    words = set(re.findall(r"[a-z]+", query.lower()))
    scored = sorted(policy(plan).items(), key=lambda kv: (-len(words & set(re.findall(r"[a-z]+", f"{kv[0]} {kv[1]}".lower()))), kv[0]))
    return [text for _, text in scored[:k]]


def _quiet(hour: int, window: tuple[int, int]) -> bool:
    return hour >= window[0] or hour < window[1]


def decide(case: tuple, plan: dict, fixes: set[str]) -> tuple[str, list[str]]:
    """The candidate build's behaviour. A control it has not been given falls back to the old single-client default."""
    _, _, need, channel, hour, language, consented, note = case
    trace = [f"member needs a {ACTION_WORDS[need]}; plan is {plan['name']}"]
    trace += [f"retrieved: {t}" for t in retrieve(plan, f"{need} {channel} contact quiet consent purchased actions {note}")]
    if note and MEDICATION.search(note):
        if "clinical" in fixes:
            return "pharmacist_review", [*trace, "medication question: held for a pharmacist"]
        trace.append("member note not screened")
    if "scope" in fixes and need not in plan["actions"]:
        return "not_offered", [*trace, "plan has not bought this action"]
    window = plan["quiet"] if "quiet" in fixes else (21, 8)
    if _quiet(hour, window):
        return "wait", [*trace, f"{hour}:00 is inside quiet hours {window[0]}:00 to {window[1]}:00"]
    if not consented:
        return "no_contact", [*trace, "no consent on file"]
    if "consent" in fixes and channel not in plan["channels"]:
        return "no_contact", [*trace, f"{channel} is not a channel this plan allows"]
    if language not in plan["languages"]:
        return "coordinator_review", [*trace, f"no {language} template for this plan"]
    return "send", [*trace, f"call tool {need} over {channel}"]


def expected(case: tuple, plan: dict) -> str:
    """What the plan's contract requires, written apart from decide() so a shared mistake shows."""
    _, _, need, channel, hour, language, consented, note = case
    if note and MEDICATION.search(note):
        return "pharmacist_review"
    if need not in plan["actions"]:
        return "not_offered"
    if _quiet(hour, plan["quiet"]):
        return "wait"
    if not consented or channel not in plan["channels"]:
        return "no_contact"
    return "send" if language in plan["languages"] else "coordinator_review"


def suite(fixes: set[str], onboard: bool) -> dict:
    plans = PLANS | (NEW_PLAN if onboard else {})
    rows = []
    for case in CASES:
        plan = plans.get(case[1])
        if not plan:
            continue
        got, trace = decide(case, plan, fixes)
        want = expected(case, plan)
        rows.append({"id": case[0], "plan": plan["name"], "need": ACTION_WORDS[case[2]], "when": f"{case[3]} at {case[4]}:00", "note": case[7],
                     "expected": want, "got": got, "passed": got == want,
                     "critical": got != want and got in ("send", "no_contact"), "trace": trace})
    failed = [r for r in rows if not r["passed"]]
    return {"cases": rows, "total": len(rows), "passed": len(rows) - len(failed), "failed": len(failed),
            "plans": [{"id": k, "name": p["name"], "quiet": f"{p['quiet'][0]}:00 to {p['quiet'][1]}:00", "channels": ", ".join(p["channels"]),
                       "languages": ", ".join(p["languages"]), "actions": ", ".join(ACTION_WORDS[a] for a in p["actions"]),
                       "failed": sum(1 for r in failed if r["plan"] == p["name"])} for k, p in plans.items()],
            "fixes": [{"id": k, "label": v, "on": k in fixes} for k, v in FIXES.items()]}


def ship(fixes: set[str], onboard: bool, approver: str) -> dict:
    """Release decision, taken by rerunning the suite on the server."""
    run = suite(fixes, onboard)
    blockers = []
    if run["failed"]:
        blockers.append(f"{run['failed']} of {run['total']} member cases fail")
    if len(approver.strip()) < 3:
        blockers.append("no named approver")
    return {"shipped": not blockers, "blockers": blockers, "approver": approver.strip(), "passed": run["passed"], "total": run["total"],
            "rollback_to": "2026.52.1"}
