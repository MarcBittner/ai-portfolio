"""One ticket through the pipeline, with the line between code, model and person stated per step."""

from . import classify as clf
from . import simulate
from .data import ACCOUNTS, ASSISTED_SHARE, MINUTES, PLANS, TICKETS

AUTO_CAUSES = {"sample_rate_missing", "sample_rate_mismatch", "language_mismatch", "keepalive_missing",
               "latency_config", "model_retired"}
HUMAN_REASON = {
    "scope_missing": "Issuing or widening a credential needs a person to confirm who is asking.",
    "concurrency_limit": "Raising a limit is a commercial decision and an expansion signal for sales.",
    "incident": "One incident, one status message: a person owns the communication, not a reply per ticket.",
    "billing": "Money questions are never answered automatically.",
    "security": "A leaked credential is revoked and reviewed by a person at once.",
    "feature_request": "Goes to product as voice-of-customer input; a person decides what to say.",
    "unknown": "Not enough evidence to classify: a person reads it.",
}
BY_ID = {t["id"]: t for t in TICKETS}


def health(account_id: str) -> str:
    trend = ACCOUNTS[account_id]["trend"]
    return "at_risk" if trend <= -30 else "watch" if trend <= -10 else "healthy"


def analyse(ticket: dict) -> dict:
    acct = ACCOUNTS[ticket["account"]]
    c = clf.classify(ticket)
    cat = c["category"]
    technical = cat in simulate.CAUSES
    fix = simulate.diagnose_and_fix(ticket["request"], ticket["sample"], acct["plan"])
    agree = technical and fix["cause"] == cat
    reasons: list[str] = []
    if not technical:
        route = "human"
        reasons.append(HUMAN_REASON[cat])
    elif fix["cause"] is None:
        route = "human"
        reasons.append("The simulator could not reproduce a failure from the pasted request.")
    elif not agree:
        route = "human"
        reasons.append(f"Text and logs say {cat}; the replay says {fix['cause']}. Two independent checks disagree, so a person decides.")
    elif cat not in AUTO_CAUSES:
        route = "human"
        reasons.append(HUMAN_REASON[cat])
    elif not fix["verified"]:
        route = "human"
        reasons.append("The proposed fix did not pass the replay.")
    elif health(ticket["account"]) == "at_risk":
        route = "human"
        reasons.append(f"Usage is down {-acct['trend']}% in 30 days: a person should reach out. Fix and draft are ready.")
    else:
        route = "auto"
        reasons.append("Safe cause, both checks agree, fix verified on the recorded sample, account healthy.")
    return {"ticket": {k: ticket[k] for k in ("id", "account", "sample", "text", "log", "request", "ts", "region")},
            "account": {"id": ticket["account"], "name": acct["name"], "plan": acct["plan"], "limit": PLANS[acct["plan"]],
                        "trend": acct["trend"], "health": health(ticket["account"])},
            "classification": c, "replay": fix, "agree": agree, "route": route, "reasons": reasons,
            "steps": steps(c, fix, route, technical)}


def steps(c: dict, fix: dict, route: str, technical: bool) -> list[dict]:
    rep = fix["original"]
    return [
        {"n": 1, "name": "Classify", "actor": "code", "out": f"{c['category']} (score {c['score']})"},
        {"n": 2, "name": "Reproduce on the recorded sample", "actor": "code",
         "out": rep["message"] if technical else "skipped: not an API-config ticket"},
        {"n": 3, "name": "Propose the fix", "actor": "code",
         "out": ", ".join(f"{k}={v}" for k, v in fix["patch"].items()) if fix["patch"] else "no configuration change"},
        {"n": 4, "name": "Verify the fix on the same sample", "actor": "code",
         "out": ("passes: " if fix["verified"] else "fails: ") + fix["after"]["message"] if fix["patch"] else "n/a"},
        {"n": 5, "name": "Draft the reply", "actor": "model", "out": "model phrases the verified facts; wording is checked, template if rejected"},
        {"n": 6, "name": "Send or hand over", "actor": "policy" if route == "auto" else "person",
         "out": "sent automatically, sampled in the weekly audit" if route == "auto" else "waits in the human queue with the draft attached"},
    ]


ANALYSES = {t["id"]: analyse(t) for t in TICKETS}


def minutes_saved(a: dict) -> float:
    cat = a["classification"]["category"]
    base = MINUTES.get(cat, 10)
    return float(base) if a["route"] == "auto" else base * ASSISTED_SHARE
