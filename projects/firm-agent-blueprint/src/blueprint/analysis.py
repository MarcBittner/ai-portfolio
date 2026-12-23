"""Workflow map from the log, then candidate agents costed against it."""
import math
from collections import Counter
from statistics import mean, median

from .firm import ATTORNEYS, CASE_TYPES, activity_log

AGENTS = [
    {"key": "records", "name": "Records and bills chaser", "steps": ["records", "bills"], "hours": .50, "days": .30,
     "weeks": 2, "trigger": "A matter has a provider with no records or bill, or a request unanswered for 30 days.",
     "reads": "Intake and check-in notes, the document index, the request log.",
     "does": "Lists what is missing and drafts each follow-up request.",
     "approval": "A case manager sends every request.",
     "measure": "Days from last treatment to a complete file."},
    {"key": "chronology", "name": "Chronology drafter", "steps": ["chronology"], "hours": .60, "days": .50,
     "weeks": 3, "trigger": "The file is marked complete.", "reads": "Medical records or the event documents.",
     "does": "Drafts a dated chronology with a page cite on every line.",
     "approval": "A paralegal checks cites before an attorney sees it.", "measure": "Paralegal hours per chronology."},
    {"key": "demand", "name": "Demand package assembler", "steps": ["demand"], "hours": .45, "days": .40,
     "weeks": 3, "trigger": "The chronology is approved.", "reads": "Chronology, ledger, the firm's past demands.",
     "does": "Assembles exhibits and a first draft in the firm's structure.",
     "approval": "An associate writes the valuation; a partner signs.", "measure": "Days from complete file to sent."},
    {"key": "intake", "name": "Intake screener", "steps": ["intake", "open"], "hours": .40, "days": .50,
     "weeks": 2, "trigger": "A new enquiry arrives.", "reads": "Call notes, web form, the firm's accept rules.",
     "does": "Asks the missing questions, flags deadline and conflict risk, drafts the file.",
     "approval": "An intake specialist accepts or declines. The agent never does.",
     "measure": "Hours from enquiry to signed retainer."},
    {"key": "checkin", "name": "Treatment check-in", "steps": ["treatment"], "hours": .35, "days": 0,
     "weeks": 2, "trigger": "A client is due for a check-in.", "reads": "Last visit, appointments, prior replies.",
     "does": "Drafts the message and notes new providers from the reply.",
     "approval": "A case manager sends and owns every conversation.", "measure": "Clients silent for over 30 days."},
    {"key": "disburse", "name": "Disbursement preparer", "steps": ["disburse"], "hours": .35, "days": .20,
     "weeks": 2, "trigger": "A settlement is accepted.", "reads": "Settlement, fee agreement, liens ledger.",
     "does": "Drafts the client statement and flags liens with no final figure.",
     "approval": "A paralegal reconciles; an attorney releases funds.", "measure": "Days from acceptance to payout."},
]


def _by_matter(rows):
    out = {}
    for r in rows:
        out.setdefault(r["matter"], []).append(r)
    return list(out.values())


def headline(rows) -> dict:
    matters = _by_matter(rows)
    return {
        "matters": len(matters),
        "cases_per_attorney": len(matters) / ATTORNEYS,
        "cycle_days": median(sum(r["days"] for r in m) for m in matters),
        "revenue_per_matter": mean(m[0]["fee"] for m in matters),
    }


def workflow_map(case_type: str) -> dict:
    label, steps, matters, _ = CASE_TYPES[case_type]
    rows = [r for r in activity_log() if r["case_type"] == case_type]
    total_days = sum(median(r["days"] for r in rows if r["step"] == s[0]) for s in steps)
    out = []
    for key, name, written, *_ in steps:
        mine = [r for r in rows if r["step"] == key]
        role, count = Counter(r["role"] for r in mine).most_common(1)[0]
        days = median(r["days"] for r in mine)
        out.append({
            "key": key, "name": name, "manual": written, "actual": role, "actual_share": count / len(mine),
            "mismatch": role != written, "days": days, "day_share": days / total_days,
            "hours": mean(r["hours"] for r in mine), "sent_back": sum(r["loops"] > 0 for r in mine) / len(mine),
        })
    return {"case_type": case_type, "label": label, "matters": matters, "steps": out, **headline(rows)}


def plan(first_wave: list[str], shares: dict[str, float] | None = None) -> dict:
    """Capacity assumes hands-on case work is what limits how many matters the firm can take."""
    rows = activity_log()
    base = headline(rows)
    total_hours = sum(r["hours"] for r in rows)
    agents = []
    for a in AGENTS:
        share = (shares or {}).get(a["key"], a["hours"])
        if not (math.isfinite(share) and 0 <= share <= .9):
            raise ValueError("share must be between 0 and 0.9")
        hours = sum(r["hours"] for r in rows if r["step"] in a["steps"]) * share
        days = sum(median(r["days"] for r in rows if r["step"] == s) for s in a["steps"]) * a["days"]
        agents.append({**a, "share": share, "hours_saved": hours, "days_removed": days,
                       "hours_per_week_built": hours / a["weeks"], "chosen": a["key"] in first_wave})
    agents.sort(key=lambda a: a["hours_per_week_built"], reverse=True)

    saved = {s: a["share"] for a in agents if a["chosen"] for s in a["steps"]}
    faster = {s: a["days"] for a in agents if a["chosen"] for s in a["steps"]}
    after_rows = [{**r, "hours": r["hours"] * (1 - saved.get(r["step"], 0)),
                   "days": r["days"] * (1 - faster.get(r["step"], 0))} for r in rows]
    after = headline(after_rows)
    after["cases_per_attorney"] = base["cases_per_attorney"] * total_hours / sum(r["hours"] for r in after_rows)
    after["matters"] = round(after["cases_per_attorney"] * ATTORNEYS)
    return {"before": base, "after": after, "agents": agents,
            "hours_saved": total_hours - sum(r["hours"] for r in after_rows),
            "build_weeks": sum(a["weeks"] for a in agents if a["chosen"])}
