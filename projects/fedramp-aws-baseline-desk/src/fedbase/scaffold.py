"""Self-service request -> the template inputs, then the files. Keyword reading only: no model writes Terraform."""

from __future__ import annotations

import re

from . import controls

KINDS = {"postgres": "database", "database": "database", "db": "database", "bucket": "bucket", "storage": "bucket", "queue": "queue", "api": "service", "service": "service", "worker": "service"}
FORBIDDEN = re.compile(r"\b(admin|administrator|root|0\.0\.0\.0|public|unencrypted|no backup|skip)\b", re.I)


def read_request(text: str) -> dict:
    t = text.lower()
    name = re.search(r"(?:called|named)\s+([a-z][a-z0-9-]{1,30})", t)
    kind = next((v for k, v in KINDS.items() if re.search(rf"\b{k}\b", t)), "service")
    env = "prod" if "prod" in t else "staging" if "stag" in t else "dev"
    days = re.search(r"(\d+)\s*(?:day|d)\b", t)
    asked = FORBIDDEN.findall(text)
    return {"name": name.group(1) if name else "new-service", "kind": kind, "env": env, "backup_days": max(7, int(days.group(1))) if days else 14, "refused": sorted({a.lower() for a in asked})}


def render(req: dict) -> dict:
    n, env = req["name"], req["env"]
    tags = f'{{ owner = "platform", service = "{n}", env = "{env}" }}'
    tf = f'''module "{n.replace("-", "_")}" {{
  source        = "git::https://example.invalid/modules//fedramp-{req["kind"]}?ref=v1.4.0"
  name          = "{n}"
  environment   = "{env}"
  kms_key_arn   = module.baseline.kms_key_arn
  backup_days   = {req["backup_days"]}
  log_retention = 400
  tags          = {tags}
}}
'''
    ci = f"stages: [fmt, validate, baseline-audit, plan, approve, apply, drift-check]\nbaseline-audit:\n  script: fedbase audit plan.json --fail-on any\ndrift-check:\n  schedule: every 6h\n  script: fedbase drift --declared state.json --live snapshot.json\n"
    files = {f"{n}/main.tf": tf, f"{n}/.gitlab-ci.yml": ci}
    plan = {"resource_changes": [{"address": f"module.{n}.aws_cloudwatch_log_group.app", "type": "aws_cloudwatch_log_group", "change": {"actions": ["create"], "after": {"retention_in_days": 400}}}]}
    if req["kind"] == "database":
        plan["resource_changes"].append({"address": f"module.{n}.aws_db_instance.main", "type": "aws_db_instance", "change": {"actions": ["create"], "after": {"storage_encrypted": True, "kms_key_id": "alias/baseline", "publicly_accessible": False, "backup_retention_period": req["backup_days"], "tags": {"owner": "platform", "service": n, "env": env}}}})
    return {"request": req, "files": files, "audit": controls.audit_plan(plan)}
