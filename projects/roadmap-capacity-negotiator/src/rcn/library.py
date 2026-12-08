"""Fictional streaming data-replication platform, one quarter (13 weeks). All figures are made up."""

QUARTER_WEEKS = 13
ENG_NET_WEEKS = 9
SLO_FREEZE_SHARE = 0.30
HIRE_MIN_DENSITY = 15
SIZES = {"S": 6, "M": 14, "L": 26}

TEAMS = {
    "connectors": {"name": "Connectors", "capacity": 70, "oncall": 0.15, "burn": 1.4, "slo": "capture lag p99 under 5 s",
                   "next_pipeline": 40},
    "runtime": {"name": "Runtime", "capacity": 44, "oncall": 0.20, "burn": 0.5, "slo": "no data loss on failover",
                "next_pipeline": 30},
    "control": {"name": "Control plane", "capacity": 36, "oncall": 0.10, "burn": 0.3, "slo": "API availability 99.9%",
                "next_pipeline": 20},
    "transforms": {"name": "Transforms", "capacity": 34, "oncall": 0.10, "burn": 0.2, "slo": "preview under 3 s",
                   "next_pipeline": 15},
    "ai": {"name": "AI features", "capacity": 24, "oncall": 0.05, "burn": 0.1, "slo": "suggestion latency p95 under 4 s",
           "next_pipeline": 12},
}

BUGS = {
    "connectors": [("B1", 1, 5, "Capture stalls on large transactions"), ("B2", 2, 4, "Duplicate rows after resume"),
                   ("B3", 3, 6, "Type mapping typo")],
    "runtime": [("B4", 1, 4, "Checkpoint not flushed on shutdown")],
    "control": [("B5", 2, 3, "Role changes lag by minutes")],
    "transforms": [("B6", 2, 3, "Preview shows stale schema")],
    "ai": [],
}

REQUESTS = [
    {"id": "R1", "title": "SOC 2 evidence automation", "source": "Compliance", "team": "control", "weeks": 14, "arr": 600, "deadline": 10, "dep": None},
    {"id": "R2", "title": "Field-level encryption for regulated customers", "source": "Compliance", "team": "runtime", "weeks": 18, "arr": 400, "deadline": 9, "dep": None},
    {"id": "R3", "title": "Oracle log-based capture, general availability", "source": "Sales", "team": "connectors", "weeks": 30, "arr": 900, "deadline": None, "dep": None},
    {"id": "R4", "title": "Warehouse destination with exactly-once merge", "source": "Sales", "team": "connectors", "weeks": 20, "arr": 500, "deadline": None, "dep": None},
    {"id": "R5", "title": "Schema-evolution handling in captures", "source": "Support", "team": "runtime", "weeks": 16, "arr": 250, "deadline": None, "dep": None},
    {"id": "R6", "title": "SQL editor preview and autocomplete", "source": "Product", "team": "transforms", "weeks": 14, "arr": 120, "deadline": None, "dep": None},
    {"id": "R7", "title": "Natural-language transform authoring", "source": "CTO", "team": "ai", "weeks": 20, "arr": 300, "deadline": None, "dep": None},
    {"id": "R8", "title": "Connector error explainer for support", "source": "Support", "team": "ai", "weeks": 8, "arr": 80, "deadline": None, "dep": None},
    {"id": "R9", "title": "Usage-based billing metering", "source": "Finance", "team": "control", "weeks": 12, "arr": 200, "deadline": None, "dep": None},
    {"id": "R10", "title": "Backfill throughput 3x", "source": "Sales", "team": "runtime", "weeks": 24, "arr": 450, "deadline": None, "dep": None},
    {"id": "R11", "title": "Self-serve connector config validator", "source": "Support", "team": "connectors", "weeks": 10, "arr": 150, "deadline": None, "dep": None},
    {"id": "R12", "title": "Org-level access roles for dashboards", "source": "Sales", "team": "control", "weeks": 16, "arr": 350, "deadline": None, "dep": "R1"},
    {"id": "R13", "title": "Infrastructure-as-code provider", "source": "Product", "team": "control", "weeks": 10, "arr": 90, "deadline": None, "dep": None},
]

SCENARIOS = {
    "lose_runtime": "Runtime loses an engineer for the quarter",
    "slo_fixed": "Connectors capture-lag fix lands (burn drops to 40%)",
    "new_ask": "Sales adds: Postgres failover with zero data loss (12 weeks, $700k)",
    "borrow_bugs": "Take Connectors' bug reserve to fund more features",
}
NEW_ASK = {"id": "R14", "title": "Postgres failover with zero data loss", "source": "Sales", "team": "runtime", "weeks": 12, "arr": 700, "deadline": None, "dep": None}

INTAKE_SAMPLES = [
    {"id": "M1", "arr": 1200, "source": "Sales", "text": "Two prospects need Kafka-style ordering guarantees on the MySQL capture, they asked if we can ship it this quarter."},
    {"id": "M2", "arr": 60, "source": "Support", "text": "Customers keep pasting raw stack traces from the connector log, can we have the assistant summarize them for the user?"},
    {"id": "M3", "arr": 250, "source": "Marketing", "text": "Launch webinar needs a usage dashboard and per-tenant invoices in the console by month end."},
]

LABELLED = [
    ("Add a new source connector for Salesforce change events", "connectors", "L"),
    ("The Postgres capture falls behind on big batch loads", "connectors", "M"),
    ("Support wants a quick check that flags a bad connector config", "connectors", "S"),
    ("Checkpoint recovery should survive node loss during backfill", "runtime", "L"),
    ("Handle column renames without restarting the capture", "runtime", "M"),
    ("Encrypt payloads at rest for the regulated tier", "runtime", "M"),
    ("Single sign-on role mapping for the web console", "control", "M"),
    ("Invoices per tenant and usage metering in the API", "control", "L"),
    ("Add a terraform resource for materializations", "control", "S"),
    ("SQL derivation editor needs better preview of results", "transforms", "M"),
    ("Let users test a derivation against sample documents", "transforms", "S"),
    ("Assistant that writes a transform from a plain-English description", "ai", "L"),
    ("Summarize connector errors for support agents with the model", "ai", "S"),
    ("LLM suggestion for fixing a failed schema inference", "ai", "M"),
]
