"""The written rules: which tier an app is in, what that tier must prove, who may accept a gap, and what an app is worth."""
from datetime import date

WEEKS = 46
COMPANY_WIDE = 25
SECURITY_HOURS = {0: 0, 1: 0, 2: 4, 3: 12}
SUPPORT_HOURS = {0: 0, 1: 1, 2: 5, 3: 12}
TIER_NAMES = {0: "Personal tool", 1: "Team tool", 2: "Business app", 3: "Critical app"}
APPROVERS = {"builder": ("Builder", 0), "head": ("Department head", 1), "director": ("Director of AI operations", 2),
             "security": ("Security lead", 3)}
MAX_DAYS = {1: 90, 2: 60, 3: 30}
DATA = ["none", "internal", "personal", "regulated"]

# until: the highest tier where the gap may be accepted for a while; 0 means never.
# hours: engineer hours to close it. fixer "builder" means engineers cannot close it.
# stops: when the app is in use, this gap means switch it off today.
CONTROLS = [
    {"id": "SEC-1", "title": "No key or password in the code", "tier": 0, "until": 0, "hours": 2, "fixer": "engineer", "stops": False},
    {"id": "SEC-2", "title": "Typed text cannot become a command", "tier": 1, "until": 0, "hours": 4, "fixer": "engineer", "stops": True},
    {"id": "AI-1", "title": "Model text is never run as code or SQL", "tier": 0, "until": 0, "hours": 8, "fixer": "engineer", "stops": True},
    {"id": "AI-2", "title": "A person or a fixed list decides before model output changes anything", "tier": 1, "until": 0,
     "hours": 12, "fixer": "engineer", "stops": True},
    {"id": "DATA-1", "title": "Personal data goes to approved hosts only", "tier": 0, "until": 0, "hours": 6, "fixer": "engineer",
     "stops": True},
    {"id": "ACC-1", "title": "Every page asks who you are and can refuse", "tier": 1, "until": 1, "hours": 6, "fixer": "engineer",
     "stops": False},
    {"id": "READ-1", "title": "All of the source code could be read", "tier": 1, "until": 0, "hours": 16, "fixer": "engineer",
     "stops": False},
    {"id": "READ-2", "title": "Every library it uses is one this check understands", "tier": 1, "until": 2, "hours": 2,
     "fixer": "engineer", "stops": False},
    {"id": "REL-1", "title": "Outside calls give up after a time limit", "tier": 2, "until": 2, "hours": 2, "fixer": "engineer",
     "stops": False},
    {"id": "QA-1", "title": "Tests call the app and check the result", "tier": 2, "until": 3, "hours": 10, "fixer": "engineer",
     "stops": False},
    {"id": "QA-2", "title": "Ten real cases with the right answer written down", "tier": 2, "until": 2, "hours": 0,
     "fixer": "builder", "stops": False},
    {"id": "OPS-1", "title": "Library versions are fixed", "tier": 1, "until": 2, "hours": 1, "fixer": "engineer", "stops": False},
    {"id": "OPS-2", "title": "It does not depend on one person's computer", "tier": 1, "until": 1, "hours": 3, "fixer": "engineer",
     "stops": False},
    {"id": "OPS-3", "title": "Every change it makes leaves a log entry", "tier": 2, "until": 2, "hours": 3, "fixer": "engineer",
     "stops": False},
    {"id": "OWN-1", "title": "A second person can look after it", "tier": 1, "until": 1, "hours": 0, "fixer": "builder", "stops": False},
]
BY_ID = {c["id"]: c for c in CONTROLS}


def tier(form: dict, facts: dict) -> dict:
    """The highest tier any one rule asks for. The worse of the form and the code counts."""
    reasons = []
    if form["people"] > 1 or form["audience"] != "builder":
        reasons.append((1, f"{form['people']} people use it", "form", None))
    if form["people"] > COMPANY_WIDE or form["audience"] == "company":
        reasons.append((2, f"It is used beyond one team (more than {COMPANY_WIDE} people, or company-wide)", "form", None))
    if form["audience"] == "customers":
        reasons.append((3, "Customers use it", "form", None))
    for level, need in (("personal", 2), ("regulated", 3)):
        if form["data"] == level:
            reasons.append((need, f"It handles {level} data", "form", None))
        if facts["data"]["level"] == level:
            seen = [e for e in facts["data"]["evidence"] if e["level"] == level]
            reasons.append((need, f"It handles {level} data ({', '.join(dict.fromkeys(e['what'] for e in seen[:4]))})", "code",
                            seen[0] if seen else None))
    if form["action"] == "writes":
        reasons.append((2, "It changes records or sends messages", "form", None))
    if facts["acts"]:
        reasons.append((2, f"It {facts['acts'][0]['what']}", "code", facts["acts"][0]))
    if facts["unattended"]:
        reasons.append((3, f"Model output {facts['unattended'][0]['what']} and nobody approves it", "code", facts["unattended"][0]))
    if not reasons:
        reasons.append((0, "Only the builder uses it and it changes nothing", "form", None))
    top = max(r[0] for r in reasons)
    return {"tier": top, "form_tier": max((r[0] for r in reasons if r[2] == "form"), default=0),
            "reasons": [{"tier": t, "text": w, "source": s, "at": at} for t, w, s, at in sorted(reasons, key=lambda r: -r[0])]}


def worth(form: dict, tier: int, engineer_hours: float, rates: dict) -> dict:
    """First-year worth. Hours still to be spent count even when a gap was accepted: later is not never."""
    saved = form["people"] * form["hours"] * WEEKS * rates["staff"]
    counted = 1 if form["measured"] else rates["unmeasured"] / 100
    gain = (saved + form["revenue"]) * counted
    run, support = form["run_cost"] * 12, SUPPORT_HOURS[tier] * 12 * rates["engineer"]
    once = (engineer_hours + SECURITY_HOURS[tier]) * rates["engineer"]
    return {"claimed": round(saved + form["revenue"]), "gain": round(gain), "run": round(run), "support": round(support),
            "once": round(once), "net": round(gain - run - support - once)}


def acceptance_problem(control: str, tier: int, approver: str, until: date, instead: str, findings: list[dict], today: date) -> str:
    """Why this gap may not be accepted this way, or an empty string."""
    rule = BY_ID.get(control)
    if not rule:
        return "There is no such check"
    if not findings:
        return f"{control} has no open gap to accept"
    if rule["until"] == 0:
        return f"{control} cannot be accepted at any tier. It has to be fixed"
    if tier > rule["until"]:
        return f"{control} cannot be accepted for a tier {tier} app. It has to be fixed"
    title, rank = APPROVERS.get(approver, ("", -1))
    if rank < 0:
        return "Choose who accepts the risk"
    if rank == 0:
        return "The builder cannot accept a risk in their own app"
    if rank < tier:
        needed = next(name for name, r in APPROVERS.values() if r >= tier)
        return f"A tier {tier} risk needs the {needed}. {title} is not enough"
    if until < today:
        return "The end date is in the past"
    if (until - today).days > MAX_DAYS[tier]:
        return f"A tier {tier} risk can be accepted for {MAX_DAYS[tier]} days at most"
    if len(instead.strip()) < 15:
        return "Say what protects people instead until it is fixed"
    return ""
