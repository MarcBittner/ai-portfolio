"""Bug bounty, dependency and code scanning findings with a fix deadline per severity."""
from datetime import date, timedelta

TODAY = date(2026, 6, 15)
DUE_DAYS = {"critical": 2, "high": 7, "medium": 30, "low": 90}
PAYOUT = {"critical": 5000, "high": 2000, "medium": 600, "low": 150}
NEXT = {"new": ("reproduce",), "open": ("fix",), "retest": ("pass", "fail"), "closed": ()}

_SEED = [
    ("BB-211", "Bounty", "backend", "Sign-in without bot check", "Password recovery accepts unlimited scripted requests",
     "Identity", None, "new", 1),
    ("BB-204", "Bounty", "iOS", "Sign-in without bot check", "Mobile sign-in accepts requests from outside the app",
     "Identity", "high", "open", 9),
    ("BB-198", "Bounty", "web", "Object access not checked", "Another player's private game notes readable by ID",
     "Play", "high", "retest", 6),
    ("BB-187", "Bounty", "Android", "Object access not checked", "Club member list readable for private clubs",
     "Community", "medium", "open", 19),
    ("DEP-77", "Dependency", "backend", "Vulnerable package", "Image library with remote code execution in avatars",
     "Platform", "critical", "open", 3),
    ("CS-41", "Code scanning", "backend", "Injection", "Search filter builds SQL from text", "Data", "high", "open", 4),
    ("BB-190", "Bounty", "web", "Script injection", "Profile bio renders a script in the tournament lobby",
     "Community", "medium", "open", 12),
    ("DEP-71", "Dependency", "Android", "Vulnerable package", "Old TLS helper in the Android build", "Mobile",
     "low", "open", 40),
]


def seed() -> list[dict]:
    return [{"id": i, "source": s, "platform": p, "bug_class": c, "title": t, "team": team, "severity": sev, "status": st,
                 "reported": (TODAY - timedelta(days=age)).isoformat(), "paid": 0}
            for i, s, p, c, t, team, sev, st, age in _SEED]


def view(item: dict) -> dict:
    due = None
    if item["severity"]:
        due = date.fromisoformat(item["reported"]) + timedelta(days=DUE_DAYS[item["severity"]])
    late = max(0, (TODAY - due).days) if due and item["status"] != "closed" else 0
    return {**item, "due": due.isoformat() if due else None, "days_late": late, "actions": NEXT[item["status"]]}


def act(item: dict, action: str, severity: str | None = None) -> str:
    """Applies one step, or says why not. Only a passing retest closes a finding."""
    if action not in NEXT[item["status"]]:
        return f"{item['id']} is {item['status']}; cannot {action}."
    if action == "reproduce":
        if severity not in DUE_DAYS:
            return "Choose a severity when you confirm the report."
        item.update(severity=severity, status="open")
    elif action == "fix":
        item["status"] = "retest"
    elif action == "fail":
        item["status"] = "open"
    else:
        item["status"] = "closed"
        item["paid"] = PAYOUT[item["severity"]] if item["source"] == "Bounty" else 0
    return ""
