"""Invented districts, their versions of one extra-hours pay request, and invented requests."""
import random

LAW, POLICY, AGREEMENT = "State and federal wage law", "Board policy", "Bargaining agreement"

# Order in which the shared template runs the steps.
PRIMITIVES = {
    "complete": "Require the fields",
    "deadline": "Hold late requests",
    "duplicate": "Catch a repeat submission",
    "site": "Site approval",
    "grant": "Check the grant covers it",
    "rate": "Set the hourly rate",
    "overtime": "Pay overtime",
    "cabinet": "Senior approval over a limit",
    "budget": "Budget sign-off",
    "copy": "Paper copy or extra initials",
    "notice": "Send a notice",
}

DISTRICTS = {"alder": "Alder Valley", "brook": "Brookmere", "cedar": "Cedar Flats", "dune": "Dune Harbor", "elm": "Elm Ridge"}


def _s(primitive, name, source=None, **set_):
    return {"primitive": primitive, "name": name, "source": source, "set": set_}


PROCESSES = {
    "alder": [
        _s("complete", "Employee completes form A-7", POLICY),
        _s("copy", "Print and file a paper copy"),
        _s("site", "Principal approval", POLICY, who="principal"),
        _s("rate", "Payroll applies the teacher hourly rate", AGREEMENT, teacher=48, classified=27),
        _s("overtime", "Time and a half past 40 hours", LAW, after=40),
        _s("grant", "Grant office confirms the activity", POLICY),
        _s("deadline", "Late slips wait for next cycle", AGREEMENT, days=30),
        _s("notice", "Email the school secretary"),
    ],
    "brook": [
        _s("complete", "Online request filled in", POLICY),
        _s("duplicate", "Office manager looks it over"),
        _s("site", "Site administrator sign-off", POLICY, who="site administrator"),
        _s("grant", "Categorical programs check", POLICY),
        _s("rate", "Rate from salary schedule", AGREEMENT, teacher=52, classified=29),
        _s("overtime", "Overtime for classified staff", LAW, after=40),
        _s("cabinet", "Assistant superintendent over $1,500", POLICY, over=1500),
        _s("copy", "Second set of principal initials"),
    ],
    "cedar": [
        _s("complete", "Timesheet with reason code", POLICY),
        _s("site", "Principal or vice principal", POLICY, who="principal"),
        _s("rate", "Hourly rate by group", AGREEMENT, teacher=45, classified=26),
        _s("overtime", "Overtime calculation", LAW, after=40),
        _s("budget", "Business office sign-off", POLICY),
        _s("deadline", "Submit within 45 days", AGREEMENT, days=45),
        _s("notice", "Copy to department chair"),
    ],
    "dune": [
        _s("complete", "Request packet complete", POLICY),
        _s("site", "Department head approval", POLICY, who="department head"),
        _s("duplicate", "Clerk checks the binder"),
        _s("rate", "Negotiated extra-duty rate", AGREEMENT, teacher=55, classified=30),
        _s("overtime", "Overtime rule", LAW, after=40),
        _s("grant", "Funding source verified", POLICY),
        _s("cabinet", "Cabinet review over $2,500", POLICY, over=2500),
        _s("copy", "Scan the signed page to a shared drive"),
    ],
    "elm": [
        _s("complete", "Form submitted", POLICY),
        _s("site", "Supervisor approval", POLICY, who="supervisor"),
        _s("rate", "Payroll rate table", AGREEMENT, teacher=50, classified=28),
        _s("overtime", "Overtime past 40", LAW, after=40),
        _s("budget", "Fiscal services approval", POLICY),
        _s("deadline", "Cut-off 60 days after the work", AGREEMENT, days=60),
        _s("notice", "Board liaison receives a weekly list"),
    ],
}


def requests(n=240, seed=7):
    rng, out = random.Random(seed), []
    for i in range(n):
        r = {
            "id": f"R-{i + 1:03d}",
            "group": rng.choice(["teacher", "teacher", "classified"]),
            "hours": rng.choice([3, 6, 8, 12, 20, 30, 42, 46]),
            "fund": rng.choice(["general", "general", "general", "grant"]),
            "in_grant": rng.random() > 0.2,
            "days_late": rng.choice([3, 8, 12, 20, 28, 35, 50, 70]),
            "complete": rng.random() > 0.05,
            "duplicate_of": None,
        }
        if out and rng.random() < 0.06:
            first = rng.choice(out)
            r = {**first, "id": r["id"], "duplicate_of": first["id"]}
        out.append(r)
    return out
