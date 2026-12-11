"""Synthetic services of a data analytics platform and a queue of changes waiting to ship."""

SERVICES = {
    "workflow-designer-api": {"stack": "Java / Spring", "owner": "designer team", "replicas": 12, "does": "analysts build, save and run data workflows"},
    "schedule-runner": {"stack": "Python worker", "owner": "automation team", "replicas": 6, "does": "runs scheduled workflows and writes their output tables"},
    "odbc-connector-gateway": {"stack": "C++ ODBC drivers behind a Go gateway", "owner": "connectors team", "replicas": 8, "does": "connects workflows to third-party databases"},
    "dev-insights": {"stack": "Go", "owner": "developer insights team", "replicas": 4, "does": "reports build times, pipeline cost and AI tool usage per team"},
}

_SAFE = {"tests": True, "migration": None, "probes": True, "limits": True, "secret_in_env": False, "retry_safe": True, "permissions": []}


def _change(cid, title, service, author, behaviour="healthy", **facts):
    return {"id": cid, "title": title, "service": service, "author": author, "behaviour": behaviour, "facts": {**_SAFE, **facts}}


CHANGES = {c["id"]: c for c in [
    _change("C-101", "Show recently run workflows first on the Designer home screen", "workflow-designer-api", "engineer"),
    _change("C-102", "Rename workflows.owner_id to workflows.created_by", "workflow-designer-api", "engineer", migration="rename_column"),
    _change("C-103", "Show a compute cost estimate before a workflow runs", "workflow-designer-api", "agent", behaviour="errors"),
    _change("C-104", "Cache driver metadata for each connection in memory", "odbc-connector-gateway", "engineer", behaviour="leak"),
    _change("C-105", "Retry failed scheduled runs automatically", "schedule-runner", "agent", retry_safe=False, permissions=["warehouse: write to customer output tables"]),
    _change("C-106", "Let developer insights read every project's pipeline history", "dev-insights", "agent", permissions=["source control: read pipelines in all projects"]),
    _change("C-107", "Upgrade the ODBC driver manager", "odbc-connector-gateway", "agent", behaviour="upstream_outage"),
]}

LOGS = {
    "errors": [
        "workflow-designer-api canary  java.lang.NullPointerException: CostEstimator.rate() returned null",
        "workflow-designer-api canary  at CostEstimator.java:58 workspace has no compute rate configured",
        "workflow-designer-api canary  POST /workflows/{id}/run 500",
    ],
    "leak": [
        "odbc-connector-gateway canary  Last State: Terminated  Reason: OOMKilled  Exit Code: 137",
        "odbc-connector-gateway canary  driver_metadata_cache entries keep growing, no eviction",
        "odbc-connector-gateway canary  Back-off restarting failed container",
    ],
    "upstream_outage": [
        "odbc-connector-gateway canary  customer database endpoint 503 Service Unavailable",
        "odbc-connector-gateway stable  customer database endpoint 503 Service Unavailable",
        "odbc-connector-gateway stable  retry budget exhausted for customer database",
    ],
}
