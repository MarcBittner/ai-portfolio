"""The synthetic Google Cloud estate. All names, counts and prices are fictional."""

from __future__ import annotations

import copy
from typing import Any

POLICY = {
    "max_principals": 2,
    "max_apply": 8,
    "max_replace": 1,
    "max_key_age_days": 90,
    "min_backup_days": 14,
    "max_restore_age_days": 90,
    "sql_budget_usd": 150.0,
    "max_service_projects": 5,
}
SENSITIVE_PORTS = {22, 3389, 3306, 5432, 6379}
OPEN = "0.0.0.0/0"
IAP_RANGE = "35.235.240.0/20"
BACKUP_USD_GB_MONTH = 0.08
INCREMENTAL_PCT_DAY = 0.10
PITR_LOG_PCT = 0.15

ROLE_PERMS: dict[str, set[str]] = {
    "roles/storage.objectAdmin": {"storage.objects.get", "storage.objects.create",
                                  "storage.objects.delete", "storage.objects.list"},
    "roles/cloudsql.client": {"cloudsql.instances.connect", "cloudsql.instances.get"},
    "roles/run.developer": {"run.services.update", "run.services.get", "run.revisions.list"},
    "roles/iam.serviceAccountUser": {"iam.serviceAccounts.actAs"},
    "roles/artifactregistry.writer": {"artifactregistry.repositories.uploadArtifacts",
                                      "artifactregistry.repositories.downloadArtifacts"},
    "roles/secretmanager.secretAccessor": {"secretmanager.versions.access"},
    "roles/pubsub.publisher": {"pubsub.topics.publish"},
    "roles/logging.logWriter": {"logging.logEntries.create"},
    "roles/container.developer": {"container.pods.get", "container.deployments.update",
                                  "container.pods.list"},
}
EDITOR_EXTRA = {"compute.instances.delete", "bigquery.datasets.delete", "storage.buckets.delete",
                "cloudsql.instances.delete", "iam.roles.update", "resourcemanager.projects.update"}
ROLE_PERMS["roles/editor"] = set().union(*ROLE_PERMS.values()) | EDITOR_EXTRA
PRIMITIVE = ("roles/editor", "roles/owner")


def _sa(id_: str, project: str, used: list[str]) -> dict[str, Any]:
    return {"id": id_, "project": project, "roles": ["roles/editor"], "used": sorted(used)}


def seed_env() -> dict[str, Any]:
    return {
        "name": "Messaging platform on Google Cloud (synthetic)",
        "policy": dict(POLICY),
        "service_accounts": [
            _sa("ci-deployer", "prod-delivery",
                ["artifactregistry.repositories.uploadArtifacts", "run.services.update",
                 "run.services.get", "iam.serviceAccounts.actAs", "container.deployments.update",
                 "container.pods.get"]),
            _sa("api-runtime", "prod-core",
                ["cloudsql.instances.connect", "secretmanager.versions.access",
                 "logging.logEntries.create", "pubsub.topics.publish"]),
            _sa("push-delivery", "prod-core",
                ["storage.objects.get", "storage.objects.create", "pubsub.topics.publish",
                 "logging.logEntries.create"]),
            _sa("audience-export", "prod-data",
                ["storage.objects.get", "storage.objects.list", "cloudsql.instances.connect"]),
        ],
        "firewall": [
            {"id": "allow-pg-any", "network": "shared-vpc-prod", "src": [OPEN], "ports": [5432],
             "legit_7d": {"203.0.113.0/24": 1420}, "scan_7d": 311, "service_projects": 3},
            {"id": "allow-ssh-iap", "network": "shared-vpc-prod", "src": [IAP_RANGE], "ports": [22],
             "legit_7d": {IAP_RANGE: 96}, "scan_7d": 0, "service_projects": 3},
            {"id": "allow-internal", "network": "shared-vpc-prod", "src": ["10.0.0.0/8"],
             "ports": [5432, 6379, 8080], "legit_7d": {"10.0.0.0/8": 88210}, "scan_7d": 0,
             "service_projects": 3},
        ],
        "sql": [
            {"id": "pg-prod-core", "phi": True, "storage_gb": 420, "backup_days": 3, "pitr": False,
             "deletion_protection": False, "restore_test_days": 213},
            {"id": "pg-staging", "phi": False, "storage_gb": 60, "backup_days": 7, "pitr": False,
             "deletion_protection": False, "restore_test_days": 400},
        ],
        "tf_states": [
            {"id": "platform-prod", "resources": 212, "locked": False,
             "drifted": [
                 *({"addr": f"google_compute_firewall.svc_{i:02d}", "action": "update"}
                   for i in range(5)),
                 *({"addr": f"google_project_iam_member.team_{i:02d}", "action": "update"}
                   for i in range(4)),
                 *({"addr": f"google_dns_record_set.zone_{i:02d}", "action": "update"}
                   for i in range(2)),
                 {"addr": "google_compute_disk.batch_scratch", "action": "replace"},
                 {"addr": "google_sql_database_instance.reporting", "action": "replace"},
                 {"addr": "google_container_node_pool.gpu_pool", "action": "replace"},
             ]},
            {"id": "platform-dev", "resources": 96, "locked": False, "drifted": []},
        ],
        "pipeline": {"id": "deploy-prod", "runs_week": 38, "auth": "sa_key", "key_age_days": 412,
                     "plan_approval": False, "policy_check": False, "in_flight": False,
                     "dry_run_ok": True},
    }


def clone(env: dict[str, Any]) -> dict[str, Any]:
    return copy.deepcopy(env)
