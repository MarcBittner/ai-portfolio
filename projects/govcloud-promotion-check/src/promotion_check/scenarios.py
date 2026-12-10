"""Synthetic releases of a managed database platform running on Kubernetes."""

import copy

from .rules import GOV_REGION, GOV_REGISTRY

STAGING_REGISTRY = "ghcr.io/example-platform"


def _staging():
    return {
        "database-operator": {
            "image": f"{STAGING_REGISTRY}/db-operator:3.8.1",
            "region": "us-east-1",
            "replicas": 3,
            "role_arn": "arn:aws:iam::123456789012:role/db-operator",
            "tls_min_version": "1.2",
        },
        "backups": {
            "image": f"{STAGING_REGISTRY}/backup-agent:2.4.0",
            "storage_endpoint": "https://s3.us-east-1.amazonaws.com",
            "kms_key": "arn:aws:kms:us-east-1:123456789012:alias/backups",
            "schedule_hours": 6,
        },
        "prometheus": {
            "image": f"{STAGING_REGISTRY}/prometheus:2.53.0",
            "remote_write_url": "https://metrics.platform.internal",
            "alertmanager_url": "https://alerts.platform.internal",
            "retention_days": 30,
        },
        "logging": {
            "image": f"{STAGING_REGISTRY}/loki:3.1.0",
            "log_retention_days": 365,
            "tls_verify": True,
        },
        "secrets": {
            "image": f"{STAGING_REGISTRY}/vault:1.17.2",
            "public": False,
            "root_token": "vault:platform/root_token",
        },
        "messaging": {
            "image": f"{STAGING_REGISTRY}/nats:2.10.18",
            "replicas": 3,
            "public": False,
            "tls_min_version": "1.2",
        },
    }


def _gov(staging):
    gov = copy.deepcopy(staging)
    for settings in gov.values():
        settings["image"] = f"{GOV_REGISTRY}/{settings['image'].rsplit('/', 1)[-1]}"
    gov["database-operator"]["region"] = GOV_REGION
    gov["database-operator"]["role_arn"] = "arn:aws-us-gov:iam::123456789012:role/db-operator"
    gov["backups"]["storage_endpoint"] = f"https://s3-fips.{GOV_REGION}.amazonaws.com"
    gov["backups"]["kms_key"] = f"arn:aws-us-gov:kms:{GOV_REGION}:123456789012:alias/backups"
    return gov


def build():
    staging = _staging()

    first = _gov(staging)
    first["database-operator"]["role_arn"] = staging["database-operator"]["role_arn"]
    first["backups"]["storage_endpoint"] = staging["backups"]["storage_endpoint"]
    first["prometheus"]["remote_write_url"] = "https://ingest.metrics-vendor.example.com"
    first["logging"]["log_retention_days"] = 30
    first["secrets"]["root_token"] = "s.demo-not-a-real-token"
    first["messaging"]["image"] = staging["messaging"]["image"]

    hotfix = _gov(staging)
    hotfix["database-operator"]["image"] = f"{GOV_REGISTRY}/db-operator:3.8.2-hotfix"
    hotfix["database-operator"]["replicas"] = 2
    hotfix["logging"]["tls_verify"] = False
    del hotfix["prometheus"]["alertmanager_url"]

    return {
        "first-deploy": {"title": "First deploy of the region",
                         "note": "Staging config copied across with a few edits.",
                         "staging": staging, "restricted": first},
        "night-hotfix": {"title": "After a night-time hotfix",
                         "note": "Someone fixed an outage by hand in the government region.",
                         "staging": staging, "restricted": hotfix},
        "clean": {"title": "A clean release",
                  "note": "Only the differences the region requires.",
                  "staging": staging, "restricted": _gov(staging)},
    }
