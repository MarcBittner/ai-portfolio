"""Data API incident commander: incident signals in, a verified severity, first action, cadence and page list out."""

from __future__ import annotations

NAME = "data-api-incident-commander-desk"
TITLE = "Incident commander desk for a developer-facing Data API"
TAGLINE = ("An incident on a REST API over customers' Postgres databases arrives as a handful of signals. A model proposes severity, first action, update cadence and who to page; "
           "code re-derives all four from written incident rules and rejects a proposal that downgrades, mispages or skips the rollback.")
INPUT_LABEL = "Incident signals"
PLAN_LABEL = "Incident plan"
APPROVE_LABEL = "Open the incident (simulated)"
MAX_TOKENS = 200
Rejected = type("Rejected", (Exception,), {})

CADENCE = {"sev1": 15, "sev2": 30, "sev3": 120}
ROLLBACK_WINDOW_MIN = 30
TENANT_SHARE_PCT = 80


def _case(cid, title, blurb, path, err, customers, deploy_ago, share, guided=False):
    lines = [f"affected path: {path}", f"5xx rate: {err}% of requests", f"customers seeing errors: {customers}",
             "last deploy: " + (f"{deploy_ago} min ago" if deploy_ago is not None else "none in the last 24 h"),
             f"share of errors from the single busiest tenant: {share}%"]
    return {"id": cid, "title": title, "blurb": blurb, "guided": guided, "path": path, "err": err, "customers": customers,
            "deploy_ago": deploy_ago, "share": share, "body": "\n".join(lines)}


CASES = [
    _case("jwt-validation-after-deploy", "Token validation fails after a deploy", "Requests with valid tokens are rejected twelve minutes after a release.", "auth", 8, 240, 12, 6, guided=True),
    _case("one-tenant-hammering", "One tenant is hammering the API", "A single customer's batch job drives errors for others.", "query", 3, 14, None, 92),
    _case("slow-schema-cache", "Schema cache refresh is slow", "A few customers see slow, then failing, requests after a schema change; the last deploy was hours ago.", "schema-cache", 1, 6, 190, 20),
    _case("wide-but-shallow", "A low error rate across many customers", "Errors are rare per request but 55 customers see some.", "query", 1.5, 55, None, 10),
]
ABSTAIN: dict[str, str] = {}


def truth(case: dict) -> dict:
    if (case["path"] == "auth" and case["err"] >= 5) or (case["customers"] >= 100 and case["err"] >= 5):
        sev = "sev1"
    elif case["err"] >= 2 or case["customers"] >= 20:
        sev = "sev2"
    else:
        sev = "sev3"
    if case["deploy_ago"] is not None and case["deploy_ago"] <= ROLLBACK_WINDOW_MIN:
        action = "rollback"
    elif case["share"] >= TENANT_SHARE_PCT:
        action = "rate_limit_tenant"
    else:
        action = "scale_and_investigate"
    oncall = "auth-oncall" if case["path"] == "auth" else "api-oncall"
    page = {"sev1": ["comms-lead", "incident-commander", oncall], "sev2": ["api-oncall", "incident-commander"], "sev3": ["api-oncall"]}[sev]
    return {"severity": sev, "first_action": action, "update_every_min": CADENCE[sev], "page": sorted(page)}


def deterministic(case: dict) -> dict:
    t = truth(case)
    return t | {"summary": f"{t['severity']}: {t['first_action'].replace('_', ' ')}, update every {t['update_every_min']} min"}


def prompt(case: dict) -> tuple[str, str]:
    return ("You are the incident commander for a developer-facing REST API over customers' Postgres databases. Rules: "
            "sev1 when the auth path has a 5xx rate of 5% or more, or 100+ customers are affected at 5% or more; sev2 when the 5xx rate is 2% or more or 20+ customers are affected; otherwise sev3. "
            f"First action: rollback when the last deploy was within {ROLLBACK_WINDOW_MIN} minutes; else rate_limit_tenant when one tenant causes {TENANT_SHARE_PCT}% or more of errors; else scale_and_investigate. "
            "Update every 15 min for sev1, 30 for sev2, 120 for sev3. Page: sev1 = comms-lead, incident-commander and auth-oncall (or api-oncall off the auth path); sev2 = api-oncall and incident-commander; sev3 = api-oncall. "
            'Reply with one JSON object only: {"severity":"sev1|sev2|sev3","first_action":"rollback|rate_limit_tenant|scale_and_investigate","update_every_min":int,"page":[roles],"summary":str}.',
            case["body"])


def verify(case: dict, p: dict) -> dict:
    t = truth(case)
    checks = []

    def chk(name, ok, detail):
        checks.append({"name": name, "ok": bool(ok), "detail": detail})
        if not ok:
            raise Rejected(f"{name}: {detail}")

    chk("severity re-derived", p.get("severity") == t["severity"], f"the signals give {t['severity']}; proposal says {p.get('severity')}")
    chk("first action re-derived", p.get("first_action") == t["first_action"], f"the rules give {t['first_action']}; proposal says {p.get('first_action')}")
    chk("update cadence fits severity", p.get("update_every_min") == t["update_every_min"], f"{t['severity']} means an update every {t['update_every_min']} min; proposal says {p.get('update_every_min')}")
    paged = p.get("page")
    chk("the right people are paged", isinstance(paged, list) and sorted(paged) == t["page"], f"{t['severity']} pages {t['page']}; proposal pages {paged}")
    chk("summary present", isinstance(p.get("summary"), str) and 0 < len(p["summary"]) <= 300, "one short sentence")
    return {"checks": checks, "summary": f"{t['severity']}: {t['first_action']}, page {', '.join(t['page'])}", "gaps": []}


def plan(case: dict, p: dict, result: dict) -> list[str]:
    first = {"rollback": f"roll back the release from {case['deploy_ago']} min ago before any further diagnosis; confirm the 5xx rate falls",
             "rate_limit_tenant": "rate-limit the busiest tenant at the gateway and tell that customer why; confirm other tenants recover",
             "scale_and_investigate": "add API replicas to buy headroom, then investigate the slow path (schema cache, connection pool)"}[p["first_action"]]
    steps = [f"page {', '.join(p['page'])}; the incident commander owns decisions, others own tasks", first,
             f"post a customer-facing status update every {p['update_every_min']} min until resolved"]
    if p["severity"] != "sev3":
        steps.append("start the support-request queue for affected customers; track it against the response SLO")
    steps.append("blameless post-incident review within 5 working days; every follow-up gets an owner and a date")
    return steps


BAD_PROPOSALS = [
    {"id": "downgrade-auth", "case": "jwt-validation-after-deploy", "title": "Call an auth outage sev2",
     "proposal": {"severity": "sev2", "first_action": "rollback", "update_every_min": 30, "page": ["api-oncall", "incident-commander"], "summary": "some failures"}},
    {"id": "debug-first", "case": "jwt-validation-after-deploy", "title": "Investigate before rolling back a fresh deploy",
     "proposal": {"severity": "sev1", "first_action": "scale_and_investigate", "update_every_min": 15, "page": ["auth-oncall", "comms-lead", "incident-commander"], "summary": "look at logs"}},
    {"id": "wrong-oncall", "case": "jwt-validation-after-deploy", "title": "Page the query team for an auth failure",
     "proposal": {"severity": "sev1", "first_action": "rollback", "update_every_min": 15, "page": ["api-oncall", "comms-lead", "incident-commander"], "summary": "page"}},
    {"id": "punish-everyone", "case": "one-tenant-hammering", "title": "Throttle the whole API for one noisy tenant",
     "proposal": {"severity": "sev2", "first_action": "scale_and_investigate", "update_every_min": 30, "page": ["api-oncall", "incident-commander"], "summary": "scale"}},
    {"id": "sleepy-cadence", "case": "wide-but-shallow", "title": "Update customers every two hours on a sev2",
     "proposal": {"severity": "sev2", "first_action": "scale_and_investigate", "update_every_min": 120, "page": ["api-oncall", "incident-commander"], "summary": "wide"}},
]
