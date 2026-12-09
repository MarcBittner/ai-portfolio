"""Architecture rules over a cloud service inventory (one dict per service)."""

from __future__ import annotations

import copy

from .base import finding

TITLE = "Cloud service architecture reviewer"
TAGLINE = (
    "Reviews the service inventory of a contract-management platform on AWS. Code finds the design problems; "
    "a model explains them; a person approves each fix."
)
COLUMNS = [
    "name",
    "kind",
    "multi_az",
    "rpo_min",
    "target_rpo_min",
    "datastore",
    "shared_with",
    "alarms",
    "dashboards",
    "iac",
    "ai_agent_role",
    "monthly_usd",
    "baseline_usd",
]
BUDGET_STEP_LIMIT = 2000
COST_GROWTH_LIMIT = 0.40

RULES = {
    "CS-HA-001": {
        "title": "Stateful service runs in one availability zone",
        "severity": 3,
        "meaning": "one zone outage takes the service and its data offline",
    },
    "CS-DR-001": {
        "title": "Recovery point is looser than the target",
        "severity": 3,
        "meaning": "a failure would lose more recent data than the business accepts",
    },
    "CS-BND-001": {
        "title": "Datastore shared across service boundaries",
        "severity": 2,
        "meaning": "services cannot change or scale independently while they share tables",
    },
    "CS-OBS-001": {
        "title": "Service lacks alarms or dashboards",
        "severity": 2,
        "meaning": "failures are found by customers instead of by operators",
    },
    "CS-AI-001": {
        "title": "AI agent has admin rights on the service",
        "severity": 3,
        "meaning": "an agent mistake or prompt injection could change or delete production state",
    },
    "CS-IAC-001": {
        "title": "Service is not defined as code",
        "severity": 1,
        "meaning": "changes cannot be reviewed, tested or reproduced",
    },
    "CS-COST-001": {
        "title": "Monthly cost grew past the allowed margin over baseline",
        "severity": 1,
        "meaning": "spend is drifting away from what was budgeted",
    },
}


def _svc(name, kind, multi_az, rpo, target, store, shared, alarms, dash, iac, agent, cost, base):
    return {
        "name": name,
        "kind": kind,
        "multi_az": multi_az,
        "rpo_min": rpo,
        "target_rpo_min": target,
        "datastore": store,
        "shared_with": shared,
        "alarms": alarms,
        "dashboards": dash,
        "iac": iac,
        "ai_agent_role": agent,
        "monthly_usd": cost,
        "baseline_usd": base,
    }


CASES = {
    "main": {
        "label": "Contract platform, 8 services (several problems)",
        "items": [
            _svc("agreements-api", "stateful", False, 5, 5, "aurora-agreements", [], True, True, True, "read-only", 9800, 9500),
            _svc("clause-library", "stateful", True, 60, 15, "aurora-clauses", [], True, True, True, "read-only", 4200, 4100),
            _svc(
                "renewals-engine",
                "stateful",
                True,
                5,
                5,
                "aurora-agreements",
                ["agreements-api", "reports"],
                True,
                True,
                True,
                "read-only",
                3100,
                3000,
            ),
            _svc("reports", "stateless", True, 0, 0, "", [], False, True, True, "read-only", 1500, 1400),
            _svc("search-index", "stateful", True, 10, 15, "opensearch-main", [], True, True, False, "read-only", 6100, 6000),
            _svc("integration-hub", "stateless", True, 0, 0, "", [], True, True, True, "admin", 2700, 1700),
            _svc("doc-store", "stateful", False, 15, 15, "s3-docs", [], True, True, True, "read-only", 800, 800),
            _svc("notifier", "stateless", False, 0, 0, "", [], True, True, True, "read-only", 600, 580),
        ],
    },
    "clean": {
        "label": "Same platform after fixes (no findings)",
        "items": [
            _svc("agreements-api", "stateful", True, 5, 5, "aurora-agreements", [], True, True, True, "read-only", 9800, 9500),
            _svc("clause-library", "stateful", True, 10, 15, "aurora-clauses", [], True, True, True, "read-only", 4200, 4100),
            _svc("notifier", "stateless", False, 0, 0, "", [], True, True, True, "read-only", 600, 580),
            _svc("reports", "stateless", True, 0, 0, "", [], True, True, True, "none", 1500, 1400),
        ],
    },
    "holdout": {
        "label": "Edge cases: exact limits, deleted-from-scope, big budget step",
        "items": [
            _svc("ledger", "stateful", False, 5, 5, "aurora-ledger", [], True, True, True, "read-only", 11000, 11000),
            _svc(
                "catalog",
                "stateful",
                True,
                15,
                15,
                "aurora-catalog",
                ["pricing", "search", "feeds"],
                True,
                True,
                True,
                "none",
                2000,
                1429,
            ),
            _svc("pricing", "stateless", True, 0, 0, "", [], True, False, True, "admin", 1400, 1000),
            _svc("feeds", "stateless", True, 0, 0, "", [], True, True, True, "none", 1401, 1000),
            _svc("search", "stateful", True, 0, 30, "opensearch-x", ["catalog"], True, True, True, "read-only", 900, 900),
        ],
    },
}

EXPECTED = {
    "main": {
        "CS-HA-001:agreements-api",
        "CS-HA-001:doc-store",
        "CS-DR-001:clause-library",
        "CS-BND-001:renewals-engine",
        "CS-OBS-001:reports",
        "CS-IAC-001:search-index",
        "CS-AI-001:integration-hub",
        "CS-COST-001:integration-hub",
    },
    "clean": set(),
    "holdout": {
        "CS-HA-001:ledger",
        "CS-BND-001:catalog",
        "CS-BND-001:search",
        "CS-OBS-001:pricing",
        "CS-AI-001:pricing",
        "CS-COST-001:feeds",
    },
}


def check(items: list[dict]) -> list[dict]:
    out = []
    for s in items:
        n = s["name"]
        stateful = s["kind"] == "stateful"
        if stateful and not s["multi_az"]:
            up = round(s["monthly_usd"])
            blocked = (
                f"cost would rise by ${up}, above the ${BUDGET_STEP_LIMIT} per-change limit: needs budget sign-off"
                if up > BUDGET_STEP_LIMIT
                else None
            )
            out.append(
                finding(
                    RULES,
                    "CS-HA-001",
                    n,
                    {"multi_az": False, "monthly_usd": s["monthly_usd"], "added_cost_usd": up},
                    "enable multi-AZ (doubles the monthly cost)",
                    blocked,
                )
            )
        if stateful and s["rpo_min"] > s["target_rpo_min"]:
            out.append(
                finding(
                    RULES,
                    "CS-DR-001",
                    n,
                    {"rpo_min": s["rpo_min"], "target_rpo_min": s["target_rpo_min"]},
                    "tighten backups to the target recovery point",
                )
            )
        if s["shared_with"]:
            k = len(s["shared_with"])
            blocked = f"{k} other services read this datastore: needs a migration plan" if k >= 3 else None
            out.append(
                finding(
                    RULES,
                    "CS-BND-001",
                    n,
                    {"datastore": s["datastore"], "shared_with": s["shared_with"], "other_services": k},
                    "give this service its own datastore and expose an API to the others",
                    blocked,
                    bonus=k,
                )
            )
        if not (s["alarms"] and s["dashboards"]):
            out.append(
                finding(
                    RULES,
                    "CS-OBS-001",
                    n,
                    {"alarms": s["alarms"], "dashboards": s["dashboards"]},
                    "add alarms and a dashboard from the service template",
                )
            )
        if s["ai_agent_role"] == "admin":
            out.append(finding(RULES, "CS-AI-001", n, {"ai_agent_role": "admin"}, "downgrade the agent to read-only"))
        if not s["iac"]:
            out.append(finding(RULES, "CS-IAC-001", n, {"iac": False}, "import the service into the infrastructure code"))
        if s["monthly_usd"] > s["baseline_usd"] * (1 + COST_GROWTH_LIMIT):
            out.append(
                finding(
                    RULES,
                    "CS-COST-001",
                    n,
                    {"monthly_usd": s["monthly_usd"], "baseline_usd": s["baseline_usd"]},
                    "right-size to 15 percent over baseline",
                )
            )
    return out


def apply_fix(items: list[dict], rule: str, subject: str) -> list[dict]:
    out = copy.deepcopy(items)
    s = next(x for x in out if x["name"] == subject)
    if rule == "CS-HA-001":
        s["multi_az"] = True
        s["monthly_usd"] *= 2
        s["baseline_usd"] *= 2
    elif rule == "CS-DR-001":
        s["rpo_min"] = s["target_rpo_min"]
    elif rule == "CS-BND-001":
        s["shared_with"] = []
    elif rule == "CS-OBS-001":
        s["alarms"] = s["dashboards"] = True
    elif rule == "CS-AI-001":
        s["ai_agent_role"] = "read-only"
    elif rule == "CS-IAC-001":
        s["iac"] = True
    elif rule == "CS-COST-001":
        s["monthly_usd"] = round(s["baseline_usd"] * 1.15)
    return out
