"""Platform standards as plain checks. Each rule has a check, a fix and a reason."""

from __future__ import annotations

import copy
from collections.abc import Callable
from dataclasses import dataclass

RETENTION_FLOOR = 6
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


def _sensitive(s):
    return s["data_class"] == "sensitive"


def _chk_dlq(s):
    if s["subscribes"] and (not s["dlq"] or not s["max_delivery_attempts"]):
        return {"queues": len(s["subscribes"]), "dead_letter": s["dlq"]}


def _chk_role(s):
    if s["broad_role"]:
        return {"requested": "admin-level role"}


def _chk_secrets(s):
    if s["secrets_in_env"]:
        return {"secrets": len(s["secrets"])}


def _chk_public(s):
    if s["ingress"] == "public":
        return {"ingress": "public", "data_class": s["data_class"]}


def _chk_slo(s):
    if _sensitive(s) and (s["slo_target"] is None or s["slo_target"] < SLO_FLOOR):
        return {"slo_target": s["slo_target"], "floor": SLO_FLOOR}


def _chk_audit(s):
    if _sensitive(s) and (not s["audit_logs"] or (s["retention_years"] or 0) < RETENTION_FLOOR):
        return {"audit_logs": s["audit_logs"], "retention_years": s["retention_years"], "floor_years": RETENTION_FLOOR}


def _chk_tags(s):
    missing = [k for k in ("team", "cost_center") if not s[k]]
    if missing:
        return {"missing_tags": missing}


def _chk_runtime(s):
    if s["runtime"] != "serverless":
        return {"runtime": s["runtime"]}


def _chk_envs(s):
    if "staging" not in s["envs"]:
        return {"envs": s["envs"]}


RULES: dict[str, Rule] = {r.id: r for r in [
    Rule("GP-001", "Queue without a dead-letter queue", "block",
         "A call that fails to process is retried forever and holds up every call behind it.",
         _chk_dlq, lambda s: {"dlq": True, "max_delivery_attempts": s["max_delivery_attempts"] or DEFAULT_ATTEMPTS},
         f"add a dead-letter queue and cap delivery at {DEFAULT_ATTEMPTS} attempts"),
    Rule("GP-002", "Service asks for an admin role", "block",
         "An admin role reaches almost every resource in the account or project.",
         _chk_role, lambda s: {"broad_role": False}, "drop it; roles are derived from what the service uses"),
    Rule("GP-003", "Secret read from a plain environment variable", "block",
         "Plain environment variables leak into logs, plans and crash dumps.",
         _chk_secrets, lambda s: {"secrets_in_env": False}, "inject it from Secret Manager or AWS Secrets Manager"),
    Rule("GP-004", "Public ingress with no edge filter", "block",
         "A public endpoint needs a load balancer and web firewall in front of it, above all with caller data behind it.",
         _chk_public, lambda s: {"ingress": "edge"}, "put it behind a load balancer with Cloud Armor or AWS WAF"),
    Rule("GP-005", "No SLO monitor on a sensitive service", "warn",
         "Without a target nobody is paged before a frontline team notices.",
         _chk_slo, lambda s: {"slo_target": max(s["slo_target"] or 0, SLO_FLOOR)},
         f"set a {SLO_FLOOR}% SLO with Datadog burn-rate monitors"),
    Rule("GP-006", "No audit logging or retention for caller data", "block",
         "Access to sensitive data must be logged and kept for the retention window.",
         _chk_audit, lambda s: {"audit_logs": True, "retention_years": max(s["retention_years"] or 0, RETENTION_FLOOR)},
         f"turn on audit logs and keep them {RETENTION_FLOOR} years"),
    Rule("GP-007", "Cost tags missing", "warn",
         "Spend cannot be attributed to a team without team and cost-center tags.",
         _chk_tags, lambda s: {k: s[k] or "unassigned" for k in ("team", "cost_center")},
         "tag as 'unassigned' so the spend is visible; the owner must fill it in"),
    Rule("GP-008", "Runtime is off the golden path", "warn",
         "Only Cloud Run and Fargate are covered by the shared modules; anything else is hand-built.",
         _chk_runtime, lambda s: {"runtime": "serverless"}, "use Cloud Run on GCP and Fargate on AWS"),
    Rule("GP-009", "No staging environment before prod", "block",
         "Changes reach prod only after they have run in staging.",
         _chk_envs, lambda s: {"envs": ["staging", "prod"]}, "apply to staging first, then prod"),
]}


def evaluate(spec: dict) -> list[dict]:
    out = []
    for r in RULES.values():
        facts = r.check(spec)
        if facts is not None:
            out.append({"rule_id": r.id, "title": r.title, "severity": r.severity, "facts": facts,
                        "priority": WEIGHT[r.severity] + (3 if _sensitive(spec) else 0), "fix_text": r.fix_text})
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
