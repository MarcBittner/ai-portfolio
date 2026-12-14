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
    "public_bucket": ("block", "A storage bucket would be readable by allUsers or allAuthenticatedUsers. "
                      "Grant a named group or serve through a signed URL."),
    "plaintext_secret": ("block", "A secret value is written in the plan and lands in Terraform state. "
                         "Create the version outside Terraform or read it from Secret Manager."),
    "gke_open_control_plane": ("block", "The GKE control plane would accept API traffic from 0.0.0.0/0. Restrict "
                               "master authorized networks to the VPN and build ranges and enable the private endpoint."),
    "gke_privileged_pod": ("block", "A container would run privileged. Drop it and grant only the capability "
                           "needed; privileged mode is a node takeover."),
    "gke_node_metadata": ("block", "Node pools would expose the node service account through the legacy metadata "
                          "server. Enable workload identity (GKE_METADATA) so pods get their own identity."),
    "unpinned_image": ("block", "A workload image is referenced by a mutable tag. Pin it by digest "
                       "(@sha256:...) from the signed build."),
}
ANY_SOURCE = re.compile(r'source_ranges\s*=\s*\[[^\]]*"0\.0\.0\.0/0"')
PRIMITIVE = re.compile(r'\brole\s*=\s*"roles/(owner|editor)"')
PUBLIC_MEMBER = re.compile(r'\bmembers?\s*=\s*\[?[^\]]*"(allUsers|allAuthenticatedUsers)"')
SECRET_LITERAL = re.compile(r'\bsecret_data\s*=\s*"[^"(]{4,}"')
OPEN_CIDR = re.compile(r'\bcidr_block\s*=\s*"0\.0\.0\.0/0"')
PRIVILEGED = re.compile(r'\bprivileged\s*=\s*true\b')
LEGACY_META = re.compile(r'\bmode\s*=\s*"GCE_METADATA"')
IMAGE = re.compile(r'\bimage\s*=\s*"([^"]+)"')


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
        if cur.startswith("google_storage_bucket_iam") and PUBLIC_MEMBER.search(line):
            hits.append(_hit("public_bucket", n, line, cur))
        if cur.startswith("google_secret_manager_secret_version.") and SECRET_LITERAL.search(line):
            hits.append(_hit("plaintext_secret", n, line, cur))
        if cur.startswith("google_container_cluster.") and OPEN_CIDR.search(line):
            hits.append(_hit("gke_open_control_plane", n, line, cur))
        if cur.startswith(("google_container_node_pool.", "google_container_cluster.")) and LEGACY_META.search(line):
            hits.append(_hit("gke_node_metadata", n, line, cur))
        if cur.startswith("kubernetes_") and PRIVILEGED.search(line):
            hits.append(_hit("gke_privileged_pod", n, line, cur))
        m = IMAGE.search(line)
        if m and "@sha256:" not in m.group(1):
            hits.append(_hit("unpinned_image", n, line, cur))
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
    "gke-hardening": {
        "title": "Stand up the inference cluster: open API endpoint, privileged pod, legacy node metadata",
        "plan": """  # google_container_cluster.inference will be created
  + resource "google_container_cluster" "inference" {
      + name     = "inference-prod"
      + location = "us-central1"
      + master_authorized_networks_config {
          + cidr_blocks {
              + cidr_block   = "0.0.0.0/0"
              + display_name = "anywhere"
            }
        }
    }
  # google_container_node_pool.gpu will be created
  + resource "google_container_node_pool" "gpu" {
      + cluster = "inference-prod"
      + workload_metadata_config {
          + mode = "GCE_METADATA"
        }
    }
  # kubernetes_deployment.model_server will be created
  + resource "kubernetes_deployment" "model_server" {
      + security_context {
          + privileged = true
        }
      + image = "us-docker.pkg.dev/prod-ml/svc/model-server@sha256:9f2c1e7ab04d55e3c8a1b6f0d2e4c7a9b1f3e5d7c9a0b2d4f6e8a1c3e5b7d9f1"
    }
Plan: 3 to add, 0 to change, 0 to destroy.""",
    },
    "gke-fixed": {
        "title": "The same cluster with the guardrails met",
        "plan": """  # google_container_cluster.inference will be created
  + resource "google_container_cluster" "inference" {
      + name     = "inference-prod"
      + location = "us-central1"
      + master_authorized_networks_config {
          + cidr_blocks {
              + cidr_block   = "10.20.0.0/24"
              + display_name = "build and vpn"
            }
        }
    }
  # google_container_node_pool.gpu will be created
  + resource "google_container_node_pool" "gpu" {
      + cluster = "inference-prod"
      + workload_metadata_config {
          + mode = "GKE_METADATA"
        }
    }
  # kubernetes_deployment.model_server will be created
  + resource "kubernetes_deployment" "model_server" {
      + security_context {
          + privileged = false
        }
      + image = "us-docker.pkg.dev/prod-ml/svc/model-server@sha256:9f2c1e7ab04d55e3c8a1b6f0d2e4c7a9b1f3e5d7c9a0b2d4f6e8a1c3e5b7d9f1"
    }
Plan: 3 to add, 0 to change, 0 to destroy.""",
    },
    "delivery-guardrail": {
        "title": "Ship the push-delivery service: public asset bucket, inline API secret, latest tag",
        "plan": """  # google_storage_bucket_iam_member.campaign_assets will be created
  + resource "google_storage_bucket_iam_member" "campaign_assets" {
      + bucket = "campaign-assets-prod"
      + member = "allUsers"
      + role   = "roles/storage.objectViewer"
    }
  # google_secret_manager_secret_version.sms_provider_key will be created
  + resource "google_secret_manager_secret_version" "sms_provider_key" {
      + secret      = "sms-provider-key"
      + secret_data = "smsprov-prod-FAKE-0000-example"
    }
  # google_cloud_run_v2_service.push_delivery will be updated in-place
  ~ resource "google_cloud_run_v2_service" "push_delivery" {
      ~ template {
          ~ containers {
              ~ image = "us-docker.pkg.dev/prod-delivery/svc/push-delivery:latest"
            }
        }
    }
Plan: 2 to add, 1 to change, 0 to destroy.""",
    },
    "delivery-fixed": {
        "title": "The same release with the guardrails met",
        "plan": """  # google_storage_bucket_iam_member.campaign_assets will be created
  + resource "google_storage_bucket_iam_member" "campaign_assets" {
      + bucket = "campaign-assets-prod"
      + member = "group:campaign-editors@example.com"
      + role   = "roles/storage.objectViewer"
    }
  # google_secret_manager_secret_version.sms_provider_key will be created
  + resource "google_secret_manager_secret_version" "sms_provider_key" {
      + secret      = "sms-provider-key"
      + secret_data = (sensitive value)
    }
  # google_cloud_run_v2_service.push_delivery will be updated in-place
  ~ resource "google_cloud_run_v2_service" "push_delivery" {
      ~ template {
          ~ containers {
              ~ image = "us-docker.pkg.dev/prod-delivery/svc/push-delivery@sha256:9f2c1e7ab04d55e3c8a1b6f0d2e4c7a9b1f3e5d7c9a0b2d4f6e8a1c3e5b7d9f1"
            }
        }
    }
Plan: 2 to add, 1 to change, 0 to destroy.""",
    },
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
