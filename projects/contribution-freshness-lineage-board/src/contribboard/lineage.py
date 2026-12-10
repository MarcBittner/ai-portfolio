"""Column lineage with PII classes, and what each consumer can actually read."""

from __future__ import annotations

STAGES = ["payroll event log", "warehouse.contributions", "model.daily_contributions",
          "feed.recordkeeper"]
CONSUMERS = ["finance", "analyst", "ai_agent"]

# class -> consumer -> treatment
POLICY = {
    "direct_id": {"finance": "last4", "analyst": "token", "ai_agent": "hidden"},
    "pseudonym": {"finance": "clear", "analyst": "clear", "ai_agent": "token"},
    "financial": {"finance": "clear", "analyst": "clear", "ai_agent": "aggregate"},
    "business": {"finance": "clear", "analyst": "clear", "ai_agent": "clear"},
    "unclassified": {"finance": "hidden", "analyst": "hidden", "ai_agent": "hidden"},
}

COLUMNS = [
    {"name": "event_id", "class": "business", "reaches": 4},
    {"name": "employer", "class": "business", "reaches": 4},
    {"name": "participant_id", "class": "pseudonym", "reaches": 4},
    {"name": "ssn", "class": "direct_id", "reaches": 4},
    {"name": "contribution_cents", "class": "financial", "reaches": 4},
]

NEW_COLUMN = "beneficiary_ssn"


def board(scenario: str, safeguards: bool) -> dict:
    columns = [dict(c) for c in COLUMNS]
    if scenario == "new_column":
        columns.append({
            "name": NEW_COLUMN,
            "class": "unclassified",
            "reaches": 1 if safeguards else 4,
        })
    leaks = []
    for c in columns:
        if safeguards or c["class"] != "unclassified":
            c["access"] = dict(POLICY[c["class"]])
        else:
            c["access"] = {who: "clear" for who in CONSUMERS}
            leaks = [f"{c['name']} is readable in clear text by {who}" for who in CONSUMERS]
        c["path"] = STAGES[: c["reaches"]]
    held = [c["name"] for c in columns if c["class"] == "unclassified" and safeguards]
    return {"stages": STAGES, "columns": columns, "leaks": leaks, "held": held}


def mask(value: str, treatment: str) -> str:
    if treatment == "clear":
        return value
    if treatment == "last4":
        return "***-**-" + value[-4:]
    if treatment == "token":
        return "tok_" + format(sum(ord(ch) * 31**i for i, ch in enumerate(value)) % 16**8, "08x")
    return "[withheld]"
