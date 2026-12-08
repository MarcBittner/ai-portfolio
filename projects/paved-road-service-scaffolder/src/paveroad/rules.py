"""Platform standards as plain checks. Each rule has a check, a fix and a reason."""

from __future__ import annotations

import copy
from collections.abc import Callable
from dataclasses import dataclass

BROAD = ("roles/editor", "roles/owner")
RETENTION_FLOOR = 7
SLO_FLOOR = 99.9
DEFAULT_ATTEMPTS = 5
WEIGHT = {"block": 10, "warn": 4}


@dataclass(frozen=True)
class Rule:
    id: str
    title: str
    severity: str
    meaning: str
    check: Callable[[dict], dict | None]
    fix: Callable[[dict], dict]
    fix_text: str


def _chk_dlq(s):
    if s["subscribes"] and (not s["dlq"] or not s["max_delivery_attempts"]):
        return {"subscriptions": len(s["subscribes"]), "dead_letter": s["dlq"]}


def _fix_dlq(s):
    return {"dlq": True, "max_delivery_attempts": s["max_delivery_attempts"] or DEFAULT_ATTEMPTS}


def _chk_roles(s):
    bad = [r for r in s["sa_roles"] if r in BROAD]
    if bad:
        return {"broad_roles": bad}


def _chk_secrets(s):
    if s["secrets_in_env"]:
        return {"secrets": len(s["secrets"])}


def _chk_public(s):
    if s["ingress"] == "public" and s["data_class"] == "financial":
        return {"ingress": "public", "data_class": "financial", "signed": s["signed_webhook"]}


def _chk_slo(s):
    low = s["slo_target"] is None or s["slo_target"] < SLO_FLOOR
    if s["data_class"] == "financial" and (low or not s["synthetic_check"]):
        return {"slo_target": s["slo_target"], "floor": SLO_FLOOR, "synthetic_check": s["synthetic_check"]}


def _chk_audit(s):
    if s["data_class"] == "financial" and (not s["audit_logs"] or (s["retention_years"] or 0) < RETENTION_FLOOR):
        return {"audit_logs": s["audit_logs"], "retention_years": s["retention_years"], "floor_years": RETENTION_FLOOR}


def _chk_labels(s):
    missing = [k for k in ("team", "cost_center") if not s[k]]
    if missing:
        return {"missing_labels": missing}


def _chk_runtime(s):
    if s["runtime"] != "cloud-run":
        return {"runtime": s["runtime"]}


def _chk_envs(s):
    if "prod" in s["envs"] and "staging" not in s["envs"]:
        return {"envs": s["envs"]}
    if not s["envs"]:
        return {"envs": []}


RULES: dict[str, Rule] = {r.id: r for r in [
    Rule("PR-001", "Pub/Sub subscription without a dead-letter topic", "block",
         "Messages that keep failing are retried forever and can stall money movement.",
         _chk_dlq, _fix_dlq, f"add a dead-letter topic and cap delivery at {DEFAULT_ATTEMPTS} attempts"),
    Rule("PR-002", "Service account holds a basic role", "block",
         "Editor and owner grant access to almost every resource in the project.",
         _chk_roles, lambda s: {"sa_roles": []}, "drop it; roles are derived from what the service uses"),
    Rule("PR-003", "Secret read from an environment variable", "block",
         "Environment variables leak into logs, plans and crash dumps.",
         _chk_secrets, lambda s: {"secrets_in_env": False}, "mount the secret from Secret Manager"),
    Rule("PR-004", "Public ingress on a service that handles money", "block",
         "A public endpoint for financial data needs request signing and an edge filter.",
         _chk_public, lambda s: {"ingress": "lb-armor", "signed_webhook": True},
         "front it with the load balancer and Cloud Armor, and verify request signatures"),
    Rule("PR-005", "Missing SLO or synthetic check on a financial service", "warn",
         "Without a target and a probe nobody is paged before the customer notices.",
         _chk_slo, lambda s: {"slo_target": max(s["slo_target"] or 0, SLO_FLOOR), "synthetic_check": True},
         f"set the {SLO_FLOOR}% SLO with burn-rate alerts and an uptime check"),
    Rule("PR-006", "No audit logging or retention for financial data", "block",
         "Access to financial data must be logged and kept for the retention window.",
         _chk_audit, lambda s: {"audit_logs": True, "retention_years": max(s["retention_years"] or 0, RETENTION_FLOOR)},
         f"turn on data-access audit logs and keep them {RETENTION_FLOOR} years"),
    Rule("PR-007", "Cost labels missing", "warn",
         "Spend cannot be attributed to a team without team and cost-center labels.",
         _chk_labels, lambda s: {k: s[k] or "unassigned" for k in ("team", "cost_center")},
         "label as 'unassigned' so the spend is visible; the owner must fill it in"),
    Rule("PR-008", "Runtime is off the paved road", "warn",
         "Only Cloud Run is supported by the generated pipeline; anything else is hand-built.",
         _chk_runtime, lambda s: {"runtime": "cloud-run"}, "switch to Cloud Run"),
    Rule("PR-009", "No staging environment before prod", "block",
         "Changes reach prod only after they have run in staging.",
         _chk_envs, lambda s: {"envs": ["staging", *[e for e in s["envs"] if e != "staging"]] if s["envs"] else ["staging", "prod"]},
         "provision staging first, then prod"),
]}


def evaluate(spec: dict) -> list[dict]:
    out = []
    for r in RULES.values():
        facts = r.check(spec)
        if facts is not None:
            out.append({"rule_id": r.id, "title": r.title, "severity": r.severity, "facts": facts,
                        "priority": WEIGHT[r.severity] + (3 if spec["data_class"] == "financial" else 0),
                        "fix_text": r.fix_text})
    out.sort(key=lambda f: (-f["priority"], f["rule_id"]))
    return out


def apply_fix(spec: dict, rule_id: str) -> dict:
    new = copy.deepcopy(spec)
    new.update(RULES[rule_id].fix(spec))
    return new


def apply_all(spec: dict) -> dict:
    for f in evaluate(spec):
        spec = apply_fix(spec, f["rule_id"])
    return spec


def derived_roles(spec: dict) -> list[str]:
    roles = []
    if spec["datastore"] == "cloudsql":
        roles.append("roles/cloudsql.client")
    if spec["datastore"] == "bigquery":
        roles += ["roles/bigquery.dataViewer", "roles/bigquery.jobUser"]
    if spec["datastore"] == "firestore":
        roles.append("roles/datastore.user")
    if spec["subscribes"]:
        roles.append("roles/pubsub.subscriber")
    if spec["publishes"] or spec["dlq"]:
        roles.append("roles/pubsub.publisher")
    if spec["secrets"]:
        roles.append("roles/secretmanager.secretAccessor")
    roles += ["roles/logging.logWriter", "roles/monitoring.metricWriter"]
    return roles
