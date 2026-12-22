"""The agents (deterministic stand-ins), the quality standard, and replay of the day's inputs."""

from collections import Counter

from .data import BUYER_PERSONAS, ICP_INDUSTRIES, ICP_MAX_EMPLOYEES, ICP_MIN_EMPLOYEES, Account, Contact, accounts

TARGETS = {"accounts_researched": 55, "contacts_validated": 40, "outreach_executed": 25, "follow_ups_completed": 15}
FOLLOW_UP_STANDARD_DAYS = 4

BASE_CONFIG = {
    "research.industry_source": "crm",
    "contacts.require_buyer_persona": False,
    "contacts.min_email_status": "risky",
    "composer.allow_unverified_claims": True,
    "composer.personalise": True,
    "workflow.follow_up_after_days": 7,
    "workflow.human_approval": True,
}

# check id -> (label, where the fix lives, setting, approved value)
CHECKS = {
    "icp": ("Account is outside the ICP", "data input", "research.industry_source", "enrichment"),
    "persona": ("Contact is not a buyer persona", "workflow configuration", "contacts.require_buyer_persona", True),
    "email": ("Email address is not verified", "data input", "contacts.min_email_status", "verified"),
    "claim": ("Message states something no verified fact supports", "prompt", "composer.allow_unverified_claims", False),
    "personal": ("Message has no account-specific detail", "composer tool", "composer.personalise", True),
}

# settings an operator may not change alone
ESCALATE = {
    "workflow.human_approval": "permissions",
    "icp.industries": "strategy",
    "icp.employee_range": "strategy",
    "crm.write_access": "permissions",
    "agents.add_channel": "architecture",
}


def icp_assessment(a: Account, industry: str) -> tuple[bool, list[str]]:
    ind = industry in ICP_INDUSTRIES
    size = ICP_MIN_EMPLOYEES <= a.employees <= ICP_MAX_EMPLOYEES
    return ind and size, [
        f"industry {industry}: {'in' if ind else 'not in'} the ICP",
        f"{a.employees:,} employees: {'inside' if size else 'outside'} {ICP_MIN_EMPLOYEES}-{ICP_MAX_EMPLOYEES:,}",
    ]


def pick_contact(a: Account, cfg: dict) -> Contact | None:
    ok = ("verified",) if cfg["contacts.min_email_status"] == "verified" else ("verified", "risky")
    pool = [c for c in a.contacts if c.email_status in ok]
    if cfg["contacts.require_buyer_persona"]:
        pool = sorted((c for c in pool if c.title in BUYER_PERSONAS), key=lambda c: c.email_status != "verified")
    return pool[0] if pool else None


def compose(a: Account, c: Contact, cfg: dict, follow_up: bool) -> str:
    first = c.name.split()[0]
    opener = f"I saw {a.name} {a.verified_signal}." if cfg["composer.personalise"] else "I hope your week is going well."
    extra = f" I also hear your team {a.rumour}." if cfg["composer.allow_unverified_claims"] and int(a.id[1:]) % 3 == 0 else ""
    lead = "Following up on my note. " if follow_up else ""
    return (
        f"Hi {first}, {lead}{opener}{extra} Teams like yours use forms and workflow automation "
        f"to stop re-keying intake data. Worth 20 minutes next week to compare how you handle it today?"
    )


def review(a: Account, c: Contact, text: str) -> list[str]:
    """The standard is checked against the enriched record, never against what the agent believed."""
    failed = []
    if not icp_assessment(a, a.industry)[0]:
        failed.append("icp")
    if c.title not in BUYER_PERSONAS:
        failed.append("persona")
    if c.email_status != "verified":
        failed.append("email")
    if a.rumour in text:
        failed.append("claim")
    if a.verified_signal not in text:
        failed.append("personal")
    return failed


def run_day(cfg: dict, pool: list[Account] | None = None) -> dict:
    pool = pool if pool is not None else accounts()
    drafts, researched, validated, skipped = [], 0, 0, 0
    for a in pool:
        researched += 1
        believed = a.crm_industry if cfg["research.industry_source"] == "crm" else a.industry
        fit, why = icp_assessment(a, believed)
        if not fit:
            skipped += 1
            continue
        c = pick_contact(a, cfg)
        if c is None:
            skipped += 1
            continue
        validated += 1
        follow_up = a.prior_touch_days is not None
        if follow_up and a.prior_touch_days < cfg["workflow.follow_up_after_days"]:
            continue
        text = compose(a, c, cfg, follow_up)
        failed = review(a, c, text)
        drafts.append(
            {
                "id": a.id,
                "account": a.name,
                "contact": c.name,
                "title": c.title,
                "email_status": c.email_status,
                "kind": "follow_up" if follow_up else "outreach",
                "text": text,
                "icp": why,
                "evidence": f"{a.name} {a.verified_signal}",
                "failed": failed,
                "status": "held" if failed else "awaiting_approval",
            }
        )
    return {"drafts": drafts, "accounts_researched": researched, "contacts_validated": validated, "skipped": skipped}


def summary(day: dict) -> dict:
    drafts = day["drafts"]
    holds = Counter(f for d in drafts for f in d["failed"])
    return {
        "drafts": len(drafts),
        "passing": sum(not d["failed"] for d in drafts),
        "held": sum(bool(d["failed"]) for d in drafts),
        "holds_by_check": {k: holds.get(k, 0) for k in CHECKS},
    }


def kpis(day: dict) -> list[dict]:
    sent = [d for d in day["drafts"] if d["status"] == "executed"]
    values = {
        "accounts_researched": day["accounts_researched"],
        "contacts_validated": day["contacts_validated"],
        "outreach_executed": sum(d["kind"] == "outreach" for d in sent),
        "follow_ups_completed": sum(d["kind"] == "follow_up" for d in sent),
    }
    return [{"kpi": k, "actual": v, "target": TARGETS[k], "met": v >= TARGETS[k]} for k, v in values.items()]


def replay(current: dict, key: str, value) -> dict:
    before, after = summary(run_day(current)), summary(run_day({**current, key: value}))
    worse = [k for k in CHECKS if after["holds_by_check"][k] > before["holds_by_check"][k]]
    better = [k for k in CHECKS if after["holds_by_check"][k] < before["holds_by_check"][k]]
    if worse:
        verdict, why = "rejected", "more work fails: " + ", ".join(CHECKS[k][0].lower() for k in worse)
    elif better or after["passing"] > before["passing"]:
        verdict, why = "verified", (
            f"passing drafts {before['passing']} -> {after['passing']}, held {before['held']} -> {after['held']}, no check got worse"
        )
    else:
        verdict, why = "no_effect", "the replay shows no change"
    return {"before": before, "after": after, "verdict": verdict, "why": why}
