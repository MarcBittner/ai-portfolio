"""Facts -> deadline, defences, escalation, draft. All decisions are made here, in code."""

from dataclasses import dataclass
from datetime import date, timedelta

from .extract import Field
from .rules import JURISDICTIONS, SERVICE_EXTRA_DAYS, answer_deadline, sol_expired, sol_expiry

DEFENCES = {
    "D-GENERAL": (
        "General denial",
        "The defendant denies the allegations and requires the plaintiff to prove each one.",
    ),
    "D-SOL": ("Statute of limitations", "The claim was filed after the limitation period ran; it is time-barred."),
    "D-STANDING": (
        "Standing / chain of title",
        "The plaintiff has not shown it owns this debt; no assignment is attached.",
    ),
    "D-AMOUNT": (
        "Strict proof of amount",
        "No itemised statement supports the sum claimed; the plaintiff must prove it.",
    ),
    "D-SERVICE": ("Insufficient service", "The papers were not delivered in a manner the court rules recognise."),
    "D-VALIDATION": (
        "Debt validation",
        "The defendant demands validation of the debt under the federal collection-practices law.",
    ),
    "D-VENUE": ("Improper venue", "The defendant does not live in the state where the suit was filed."),
}
HIGH_AMOUNT = 15000.0
URGENT_DAYS = 5
REQUIRED = ("state", "amount", "served_date")
REVIEW_BELOW = 0.75


@dataclass
class Facts:
    state: str | None
    amount: float | None
    served: date | None
    method: str
    last_payment: date | None
    plaintiff_type: str
    defendant_state: str | None
    assignment_attached: bool
    itemized_attached: bool
    bankruptcy: bool
    military: bool


def facts_from(fields: dict[str, Field]) -> Facts:
    def val(n):
        return fields[n].value if n in fields else None

    return Facts(
        state=val("state"),
        amount=float(val("amount")) if val("amount") else None,
        served=date.fromisoformat(val("served_date")) if val("served_date") else None,
        method=val("service_method") or "unknown",
        last_payment=date.fromisoformat(val("last_payment")) if val("last_payment") else None,
        plaintiff_type=val("plaintiff_type") or "unknown",
        defendant_state=val("defendant_state"),
        assignment_attached=val("assignment_attached") == "yes",
        itemized_attached=val("itemized_attached") == "yes",
        bankruptcy=val("bankruptcy_mentioned") == "yes",
        military=val("military_mentioned") == "yes",
    )


def deadline_for(f: Facts, as_of: date) -> dict | None:
    if not (f.state in JURISDICTIONS and f.served):
        return None
    d, days = answer_deadline(f.served, f.state, f.method)
    base = JURISDICTIONS[f.state].answer_days
    return {
        "date": d.isoformat(),
        "days": days,
        "base_days": base,
        "service_extra_days": SERVICE_EXTRA_DAYS.get(f.method, 0),
        "days_left": (d - as_of).days,
        "rolled": (f.served + timedelta(days=days)) != d,
    }


def defences_for(f: Facts) -> list[dict]:
    def row(i, status, why):
        return {"id": i, "title": DEFENCES[i][0], "status": status, "why": why}

    out = [row("D-GENERAL", "applies", "Always entered so no allegation is admitted by silence.")]
    if f.last_payment and f.served and f.state in JURISDICTIONS:
        exp = sol_expiry(f.last_payment, f.state)
        if sol_expired(f.last_payment, f.served, f.state):
            out.append(
                row("D-SOL", "applies", f"Last payment {f.last_payment}; limitation ended {exp}; served {f.served}.")
            )
        else:
            out.append(row("D-SOL", "not_applicable", f"Limitation runs to {exp}; served {f.served}."))
    else:
        out.append(row("D-SOL", "needs_info", "No last-payment date, so the limitation period cannot be checked."))
    if f.plaintiff_type == "debt_buyer":
        out.append(
            row("D-STANDING", "not_applicable", "An assignment is attached.")
            if f.assignment_attached
            else row("D-STANDING", "applies", "Plaintiff is a debt buyer and no assignment is attached.")
        )
        out.append(row("D-VALIDATION", "applies", "Plaintiff is a debt buyer and must validate the debt on request."))
    else:
        out.append(row("D-STANDING", "not_applicable", "Plaintiff is not identified as a debt buyer."))
    out.append(
        row("D-AMOUNT", "not_applicable", "An itemised statement is attached.")
        if f.itemized_attached
        else row("D-AMOUNT", "applies", "No itemised statement is attached to the complaint.")
    )
    if f.method in ("mail", "posting"):
        out.append(row("D-SERVICE", "applies", f"Delivery by {f.method} is not personal service."))
    else:
        out.append(row("D-SERVICE", "not_applicable", f"Delivery was {f.method}."))
    if f.defendant_state and f.state and f.defendant_state != f.state:
        out.append(row("D-VENUE", "applies", f"Defendant lives in {f.defendant_state}; suit filed in {f.state}."))
    else:
        out.append(row("D-VENUE", "not_applicable", "Defendant's state matches the court, or is not stated."))
    return out


def escalations_for(f: Facts, fields: dict[str, Field], deadline: dict | None, dfs: list[dict]) -> list[dict]:
    out = []

    def add(i, reason, urgent=False):
        out.append({"id": i, "reason": reason, "urgent": urgent})

    if f.state and f.state not in JURISDICTIONS:
        add("E-JURISDICTION", f"{f.state} is not in the rule table; the deadline cannot be computed.")
    low = [n for n in REQUIRED if fields[n].confidence < REVIEW_BELOW]
    if low:
        add("E-LOW-CONFIDENCE", "Read with low confidence: " + ", ".join(low) + ".")
    if f.amount and f.amount > HIGH_AMOUNT:
        add("E-HIGH-AMOUNT", f"${f.amount:,.2f} is above the ${HIGH_AMOUNT:,.0f} review threshold.")
    if deadline and deadline["days_left"] <= URGENT_DAYS:
        n = deadline["days_left"]
        add("E-DEADLINE", "The answer deadline has passed." if n < 0 else f"Only {n} day(s) left to answer.", True)
    if f.bankruptcy:
        add("E-BANKRUPTCY", "The papers mention bankruptcy; an automatic stay may apply.")
    if f.military:
        add("E-MILITARY", "The papers mention military service; special protections may apply.")
    if f.last_payment and f.served and f.state in JURISDICTIONS:
        gap = (f.served - sol_expiry(f.last_payment, f.state)).days
        if abs(gap) <= 60:
            add("E-SOL-BORDER", f"Service is within {abs(gap)} days of the limitation date; the call is close.")
    return out


def money_s(x: float) -> str:
    return f"${x:,.2f}"


def date_s(d: date) -> str:
    return f"{d:%B} {d.day}, {d.year}"


def template_narration(f: Facts, deadline: dict | None, dfs: list[dict], as_of: date) -> str:
    parts = []
    if f.amount is not None:
        parts.append(f"This is a collection lawsuit claiming {money_s(f.amount)}.")
    if deadline:
        d = date.fromisoformat(deadline["date"])
        parts.append(f"Your written answer is due {date_s(d)} ({deadline['days_left']} days after {date_s(as_of)}).")
    else:
        parts.append("The answer deadline could not be computed from this summons.")
    ids = [d["id"] for d in dfs if d["status"] == "applies" and d["id"] != "D-GENERAL"]
    if ids:
        parts.append("Defences that may apply: " + ", ".join(f"[{i}]" for i in ids) + ".")
    return " ".join(parts)


def draft_answer(f: Facts, fields: dict[str, Field], deadline: dict | None, dfs: list[dict]) -> str:
    court = fields["court"].value or "[court]"
    case_no = fields["case_number"].value or "[case number]"
    plaintiff = fields["plaintiff"].value or "[plaintiff]"
    lines = [
        court.upper(),
        f"Case No. {case_no}",
        f"{plaintiff}, Plaintiff, v. [Defendant], Defendant.",
        "",
        "ANSWER TO COMPLAINT",
        "",
        f"Defendant answers the complaint seeking {money_s(f.amount) if f.amount is not None else '[amount]'}"
        + (
            f", filed on or before the answer date of {date_s(date.fromisoformat(deadline['date']))}."
            if deadline
            else "."
        ),
        "",
    ]
    for n, d in enumerate((d for d in dfs if d["status"] == "applies"), 1):
        lines.append(f"{n}. {DEFENCES[d['id']][0]} [{d['id']}]. {DEFENCES[d['id']][1]}")
    lines += ["", "Defendant asks that the complaint be dismissed.", "", "DRAFT for review. Not legal advice."]
    return "\n".join(lines)


def analyse(fields: dict[str, Field], as_of: date) -> dict:
    f = facts_from(fields)
    deadline = deadline_for(f, as_of)
    dfs = defences_for(f)
    esc = escalations_for(f, fields, deadline, dfs)
    return {
        "fields": {n: fld.to_dict() for n, fld in fields.items()},
        "as_of": as_of.isoformat(),
        "deadline": deadline,
        "defences": dfs,
        "escalations": esc,
        "needs_reviewer": bool(esc),
        "draft": draft_answer(f, fields, deadline, dfs),
        "template_narration": template_narration(f, deadline, dfs, as_of),
    }
