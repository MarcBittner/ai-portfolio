"""Invented program: a telecom operator adopting a new order platform."""

from datetime import date

TODAY = date(2027, 1, 4)

WORKSTREAMS = {
    "platform": "Platform setup",
    "integration": "Billing and network integration",
    "data": "Data migration",
    "quality": "Testing and launch",
    "change": "New way of working",
}

# "environment" is the single shared integration test environment.
CAPACITY = {
    "platform engineer": 2,
    "integration engineer": 2,
    "data engineer": 1,
    "QA lead": 2,
    "change lead": 1,
    "environment": 1,
}

DAY_COST = {
    "platform engineer": 1100,
    "integration engineer": 1200,
    "data engineer": 1150,
    "QA lead": 950,
    "change lead": 1000,
}
# A second test environment: one-off cost, and the working day it can first be used.
SECOND_ENV_COST = 20_000
SECOND_ENV_READY = 15

RELEASES = [
    {"id": "R1", "name": "Release 1: agents place new orders", "target": date(2027, 2, 12)},
    {"id": "R2", "name": "Release 2: plan changes and billing", "target": date(2027, 4, 2)},
]
LATER = {"id": "R3", "name": "Release 3 (later)", "target": date(2027, 6, 25)}

EXTERNAL = {
    "id": "billing_api",
    "name": "Client billing API sandbox",
    "owner": "Client billing lead",
    "due": date(2027, 1, 18),
}


def _task(key, ws, name, role, days, release, after=(), env=False, optional=None):
    return {
        "id": key, "workstream": ws, "name": name, "role": role, "days": days,
        "release": release, "after": list(after), "env": env, "optional": optional,
    }


# Order is priority order, and every task comes after the tasks it depends on.
TASKS = [
    _task("cfg", "platform", "Configure order catalogue", "platform engineer", 12, "R1"),
    _task("sso", "platform", "Agent sign-in and roles", "platform engineer", 8, "R1"),
    _task("net", "integration", "Network activation connector", "integration engineer", 14, "R1"),
    _task("mig1", "data", "Migrate open orders", "data engineer", 10, "R1", ["cfg"]),
    _task("sit1", "quality", "Release 1 integration test", "QA lead", 8, "R1", ["net", "sso", "mig1"], env=True),
    _task("train1", "change", "Train order agents on new flow", "change lead", 7, "R1", ["sso"]),
    _task("bill", "integration", "Billing adapter", "integration engineer", 18, "R2", ["billing_api"]),
    _task("plan", "platform", "Plan change journeys", "platform engineer", 15, "R2", ["cfg"]),
    _task("credit", "integration", "Automated credit adjustments", "integration engineer", 10, "R2", ["bill"],
          optional="Agents raise credits in the old billing screen until Release 3."),
    _task("bulk", "platform", "Bulk plan change for business accounts", "platform engineer", 9, "R2", ["plan"],
          optional="Business account changes are keyed one at a time until Release 3."),
    _task("mig2", "data", "Migrate billing history", "data engineer", 10, "R2", ["mig1", "bill"]),
    _task("rehearse", "data", "Rehearse billing history load", "data engineer", 5, "R2", ["mig2"], env=True),
    _task("credittest", "quality", "Test credit adjustments against billing", "QA lead", 6, "R2", ["credit"],
          env=True, optional=""),
    _task("sit2", "quality", "Release 2 integration test", "QA lead", 10, "R2",
          ["plan", "bill", "rehearse", "credittest", "bulk"], env=True),
    _task("train2", "change", "Move billing team to the new process", "change lead", 8, "R2", ["plan", "train1"]),
]

FINANCE = {
    "fee": 1_300_000,
    "budget": 960_000,
    "actual": 455_000,
    "program_team_per_week": 14_500,
}

CHECKS = {
    "R1": [
        ("acceptance", "Acceptance criteria signed by the client product owner"),
        ("decider", "Launch decision has one named owner"),
        ("support", "Post-launch issue owner and hours agreed"),
        ("rollback", "Rollback rehearsed in the test environment"),
    ],
    "R2": [
        ("acceptance", "Acceptance criteria signed by the client product owner"),
        ("decider", "Launch decision has one named owner"),
        ("support", "Post-launch issue owner and hours agreed"),
        ("rollback", "Billing reconciliation and rollback rehearsed"),
    ],
}
