"""Control map and risk register: impact from a fixed rubric, likelihood from the probe's affected share."""
from __future__ import annotations

CRITERIA = {
    "CC6.1": "Logical access: only authorised people and tenants reach data",
    "CC6.2": "User provisioning and removal when people leave",
    "CC6.3": "Access is limited by role and by customer (tenant)",
    "CC6.7": "Confidential data and credentials protected at rest and in transit",
    "C1.1": "Confidential customer information is identified and kept separate",
    "CC7.2": "Security-relevant activity is logged and monitored",
    "CC7.3": "Security events are evaluated",
    "CC7.4": "Incidents are responded to under a documented plan",
    "CC8.1": "Changes are authorised, reviewed and tested before release",
    "A1.2": "Backups exist for all customer data",
    "A1.3": "Recovery is tested",
    "PI1.2": "Inputs are complete and accurate when processed",
    "ML.1": "Predictive models are evaluated honestly (not a SOC 2 criterion; added for the forecasting feature)",
}

CONTROLS_OF = {
    "shared_admin": ("CC6.1", "CC6.2"),
    "tenant_leak": ("CC6.3", "C1.1"),
    "plaintext_tokens": ("CC6.7",),
    "audit_gaps": ("CC7.2",),
    "no_runbook": ("CC7.3", "CC7.4"),
    "unreviewed_deploys": ("CC8.1",),
    "backup_untested": ("A1.2", "A1.3"),
    "feed_unvalidated": ("PI1.2",),
    "leaky_backtest": ("ML.1",),
}

IMPACT = {
    "tenant_leak": (5, "A customer can read another customer's sponsorship results: an immediate enterprise-deal stopper", "Enforce the tenant filter in one data-access layer, add a cross-tenant test per endpoint", 1),
    "shared_admin": (5, "Shared and MFA-less admin access cannot be attributed and is the first thing a security reviewer asks about", "SSO with MFA for everyone, remove the shared login, offboarding checklist", 1),
    "plaintext_tokens": (4, "A database read exposes every partner integration", "Move credentials to a secrets manager and rotate them", 1),
    "backup_untested": (5, "A backup that was never restored is a hope, and one table is not in it", "Back up every table, run a restore drill, record time and result", 1),
    "unreviewed_deploys": (4, "Unreviewed changes and secrets in history fail change-management review", "Protected branch with one required review, secret scanning, rotate exposed credentials", 2),
    "audit_gaps": (4, "Exports and role changes cannot be reconstructed after an incident", "Log actor, action, tenant and time for every sensitive action; ship logs off the box", 2),
    "feed_unvalidated": (4, "Bad partner rows flow into the numbers customers pay for", "Schema and range validation at ingest; quarantine and count rejected rows", 2),
    "no_runbook": (3, "No written plan and a single on-call person", "Write the runbook, add a second on-call, run a tabletop drill", 3),
    "leaky_backtest": (3, "The predictive feature's headline accuracy would not survive a diligence question", "Time-ordered holdout, simpler model, publish the honest number", 3),
}
LABEL = {
    "tenant_leak": "Cross-tenant data exposure", "shared_admin": "Shared admin login, no MFA, stale accounts",
    "plaintext_tokens": "Partner credentials stored readable", "backup_untested": "Backups incomplete and never restored",
    "unreviewed_deploys": "Unreviewed deploys, secrets in history", "audit_gaps": "Audit log has holes",
    "feed_unvalidated": "Partner feed accepts malformed rows", "no_runbook": "No incident runbook or on-call depth",
    "leaky_backtest": "Forecast accuracy overstated",
}
PHASE = ((15, "Weeks 1-2: stabilise"), (9, "By day 30: harden"), (0, "By day 90: prevent"))


def likelihood(share: float) -> int:
    for floor, score in ((0.6, 5), (0.4, 4), (0.25, 3), (0.1, 2)):
        if share >= floor:
            return score
    return 1


def phase(score: int) -> str:
    return next(label for floor, label in PHASE if score >= floor)


def register(found: dict[str, dict]) -> list[dict]:
    rows = []
    for cls, f in found.items():
        impact, why, fix, order = IMPACT[cls]
        lk = likelihood(f["share"])
        rows.append({"class": cls, "title": LABEL[cls], "controls": list(CONTROLS_OF[cls]), "impact": impact,
                     "likelihood": lk, "risk": impact * lk, "detail": f["detail"], "why": why, "fix": fix,
                     "phase": phase(impact * lk), "_order": order})
    rows.sort(key=lambda r: (-r["risk"], -r["impact"], r["_order"], r["class"]))
    for i, r in enumerate(rows, 1):
        r["id"] = f"F-{i}"
        del r["_order"]
    return rows


def criteria_status(reg: list[dict]) -> list[dict]:
    by = {c: [r for r in reg if c in r["controls"]] for c in CRITERIA}
    return [{"id": c, "name": n, "status": "gap" if by[c] else "pass", "findings": [r["id"] for r in by[c]],
             "evidence": "; ".join(r["detail"] for r in by[c])} for c, n in CRITERIA.items()]
