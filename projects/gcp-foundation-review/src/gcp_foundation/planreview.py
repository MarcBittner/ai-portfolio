"""Policy-as-code review of a Terraform plan. Rules decide and quote the evidence lines; a model
may only explain what the rules found."""

from __future__ import annotations

import re
from typing import Any

HEADER = re.compile(r"^\s*#\s+(\S+)\s+(will be created|will be destroyed|must be replaced|"
                    r"will be updated in-place)")
SUMMARY = re.compile(r"Plan:\s*(\d+) to add,\s*(\d+) to change,\s*(\d+) to destroy")
STATEFUL = ("google_sql_database_instance", "google_compute_disk", "google_storage_bucket",
            "google_bigquery_dataset")
RULES = {
    "public_ingress": ("block", "A firewall rule would accept traffic from 0.0.0.0/0. Use the identity-aware "
                       "proxy range or the observed partner CIDR."),
    "primitive_role": ("block", "A primitive role (owner or editor) would be granted. Use the smallest "
                       "predefined roles that cover the work."),
    "stateful_replace": ("block", "A stateful resource would be destroyed. Data is lost on apply: pin the "
                         "changed argument or import the resource."),
    "sa_key": ("approval", "A long-lived service account key would be created. Use workload identity "
               "federation instead, or record why a key is unavoidable."),
}
ANY_SOURCE = re.compile(r'source_ranges\s*=\s*\[[^\]]*"0\.0\.0\.0/0"')
PRIMITIVE = re.compile(r'\brole\s*=\s*"roles/(owner|editor)"')


def review(plan: str) -> dict[str, Any]:
    hits: list[dict[str, Any]] = []
    cur = action = ""
    for n, line in enumerate(plan.splitlines(), 1):
        h = HEADER.match(line)
        if h:
            cur, action = h.groups()
            if cur.startswith("google_service_account_key.") and action == "will be created":
                hits.append(_hit("sa_key", n, line, cur))
            if cur.startswith(STATEFUL) and action in ("must be replaced", "will be destroyed"):
                hits.append(_hit("stateful_replace", n, line, cur))
            continue
        if line.lstrip().startswith("#"):
            continue
        if cur.startswith("google_compute_firewall.") and ANY_SOURCE.search(line):
            hits.append(_hit("public_ingress", n, line, cur))
        if "iam" in cur and PRIMITIVE.search(line):
            hits.append(_hit("primitive_role", n, line, cur))
    s = SUMMARY.search(plan)
    add, chg, dest = (int(x) for x in s.groups()) if s else (0, 0, 0)
    sev = {r: RULES[r][0] for r in {h["rule"] for h in hits}}
    verdict = "block" if "block" in sev.values() else ("needs_approval" if sev else "pass")
    return {"verdict": verdict, "rules": sorted(sev), "findings": hits[:8],
            "plan": {"add": add, "change": chg, "destroy": dest}, "lines": len(plan.splitlines())}


def _hit(rule: str, line: int, text: str, resource: str) -> dict[str, Any]:
    return {"rule": rule, "severity": RULES[rule][0], "line": line, "text": text.strip()[:160],
            "resource": resource, "fix": RULES[rule][1]}


SAMPLES: dict[str, dict[str, str]] = {
    "open-db": {
        "title": "Open the database to partners and give the deployer editor",
        "plan": """  # google_compute_firewall.pg_partners will be created
  + resource "google_compute_firewall" "pg_partners" {
      + name          = "allow-pg-partners"
      + network       = "shared-vpc-prod"
      + source_ranges = ["0.0.0.0/0"]
      + allow {
          + protocol = "tcp"
          + ports    = ["5432"]
        }
    }
  # google_project_iam_member.deployer will be created
  + resource "google_project_iam_member" "deployer" {
      + member = "serviceAccount:ci-deployer@prod-delivery.iam.gserviceaccount.com"
      + role   = "roles/editor"
    }
  # google_service_account_key.deployer will be created
  + resource "google_service_account_key" "deployer" {
      + service_account_id = "ci-deployer"
    }
Plan: 3 to add, 0 to change, 0 to destroy.""",
    },
    "sql-replace": {
        "title": "Upgrade the production Postgres version",
        "plan": """  # google_sql_database_instance.prod must be replaced
-/+ resource "google_sql_database_instance" "prod" {
      ~ database_version = "POSTGRES_14" -> "POSTGRES_15" # forces replacement
      ~ name             = "pg-prod-core" -> (known after apply)
        deletion_protection = false
    }
  # google_monitoring_alert_policy.sql_cpu will be updated in-place
  ~ resource "google_monitoring_alert_policy" "sql_cpu" {
      ~ display_name = "sql cpu" -> "sql cpu high"
    }
Plan: 1 to add, 1 to change, 1 to destroy.""",
    },
    "clean": {
        "title": "Add a labelled bucket and a viewer binding",
        "plan": """  # google_storage_bucket.exports will be updated in-place
  ~ resource "google_storage_bucket" "exports" {
      ~ labels = { "cost-center" = "data" }
    }
  # google_compute_firewall.internal_pg will be created
  + resource "google_compute_firewall" "internal_pg" {
      + source_ranges = ["10.128.0.0/9"]
    }
  # google_project_iam_member.auditor will be created
  + resource "google_project_iam_member" "auditor" {
      + role = "roles/viewer"
    }
Plan: 2 to add, 1 to change, 0 to destroy.""",
    },
}
