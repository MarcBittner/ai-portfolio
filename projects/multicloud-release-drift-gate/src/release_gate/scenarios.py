"""Four environments running the same release. Only the on-prem plan is captured output."""

import json
from pathlib import Path

HERE = Path(__file__).parent / "samples"
OK = {"5m": 0.0002, "30m": 0.0003, "1h": 0.0003, "6h": 0.0004}


def update(address, before, after):
    return {"address": address, "type": address.split(".")[-2],
            "change": {"actions": ["update"], "before": before, "after": after}}


def plan(*changes):
    return {"format_version": "1.2", "resource_changes": list(changes)}


def deployment(live, code):
    def shape(v):
        return {"spec": [{"replicas": v["replicas"], "template": [{"spec": [{"container": [
            {"image": v["image"], "resources": [{"limits": {"memory": v["memory"]}}]}]}]}]}]}

    return update("module.app.kubernetes_deployment.api", shape(live), shape(code))


BASE = {"replicas": "3", "memory": "512Mi", "image": "registry.internal/orchestrator-api:1.8.2"}


def build():
    onprem = json.loads((HERE / "onprem_plan.json").read_text())
    return {
        "aws-saas": {
            "title": "AWS SaaS", "note": "Healthy release: only a tag was edited by hand.",
            "plan": plan(update("module.net.aws_lb.public", {"tags": {"owner": "oncall-temp"}},
                                {"tags": {"owner": "platform"}})),
            "logs": ["api INFO release 1.8.2 healthy, 3/3 pods ready"],
            "slo": OK, "restore_age_days": 21,
        },
        "gcp-saas": {
            "title": "GCP SaaS", "note": "Pods restarting after the release.",
            "plan": plan(
                deployment({**BASE, "memory": "192Mi"}, BASE),
                update("module.db.google_sql_database_instance.main",
                       {"settings": [{"tier": "db-custom-4-15360"}]},
                       {"settings": [{"tier": "db-custom-2-7680"}]})),
            "logs": ["kubelet WARN pod api-7d9f restarted: OOMKilled (exit 137)",
                     "api ERROR 503 upstream connection reset while running a workflow",
                     "kubelet WARN pod api-5c1a restarted: OOMKilled (exit 137)"],
            "slo": {"5m": 0.031, "30m": 0.027, "1h": 0.022, "6h": 0.008}, "restore_age_days": 34,
        },
        "customer-vpc": {
            "title": "Customer VPC (Azure)", "note": "A support session left a database open.",
            "plan": plan(
                update("module.db.azurerm_postgresql_flexible_server.main",
                       {"public_network_access_enabled": True, "backup_retention_days": 7},
                       {"public_network_access_enabled": False, "backup_retention_days": 35}),
                update("module.db.azurerm_resource_group.this", {"tags": {}},
                       {"tags": {"data": "regulated"}})),
            "logs": ["postgres WARN authentication failed for user admin from external address "
                     "203.0.113.40",
                     "postgres WARN 214 connection attempts from unknown source in 10 minutes"],
            "slo": OK, "restore_age_days": 40,
        },
        "on-prem": {
            "title": "On-prem (k3s)", "note": "Captured terraform output: someone used kubectl.",
            "plan": onprem,
            "logs": ["gateway ERROR no healthy upstream for api, queue depth 412",
                     "api WARN worker pool saturated, 1/1 pods ready, requests waiting 9s",
                     "kubelet WARN pod api-9b2c restarted: OOMKilled (exit 137)"],
            "slo": {"5m": 0.012, "30m": 0.009, "1h": 0.007, "6h": 0.0065},
            "restore_age_days": 127,
        },
    }
