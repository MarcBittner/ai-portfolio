"""The platform standards. Each check returns (subject, evidence) for every place the standard is missed."""

import re
from dataclasses import dataclass
from datetime import date

REVIEW_DATE = date(2026, 6, 1)
AREAS = ["Identity", "Secrets", "Network", "Delivery", "Observability", "Recovery", "Cost"]
WEIGHT = {"critical": 4, "high": 3, "medium": 2, "low": 1}
APPS = ("azurerm_linux_web_app", "azurerm_linux_function_app", "azurerm_windows_web_app")
TAGGED = APPS + ("azurerm_storage_account", "azurerm_key_vault", "azurerm_mssql_server", "azurerm_mssql_database")
SECRET_NAME = re.compile(r"password|secret|apikey|api_key|connectionstring|connection_string|token", re.IGNORECASE)


@dataclass(frozen=True)
class Standard:
    id: str
    area: str
    severity: str
    source: str  # "plan", "pipeline" or "ops"
    title: str
    why: str
    fix: str
    effort: float  # engineer days per place fixed
    applies: object
    check: object


def of(resources, *types):
    return [r for r in resources if r["type"] in types]


def first(value) -> dict:
    """Terraform renders nested blocks as a list of objects."""
    return value[0] if isinstance(value, list) and value and isinstance(value[0], dict) else {}


def has(*types):
    return lambda resources: bool(of(resources, *types))


def broad_roles(res):
    for r in of(res, "azurerm_role_assignment"):
        v = r["values"]
        if (
            v.get("role_definition_name") in ("Owner", "Contributor")
            and re.fullmatch(r"/subscriptions/[^/]+", str(v.get("scope", "")))
            and v.get("principal_type") != "ServicePrincipal"
        ):
            yield r["address"], f"{v['role_definition_name']} on the whole subscription"


def no_identity(res):
    for r in of(res, *APPS):
        if not r["values"].get("identity"):
            yield r["address"], "no identity block"


def plain_secrets(res):
    for r in of(res, *APPS):
        for name, value in (r["values"].get("app_settings") or {}).items():
            if name != "APPLICATIONINSIGHTS_CONNECTION_STRING" and SECRET_NAME.search(name) and value and not str(value).startswith("@Microsoft.KeyVault("):
                yield r["address"], f"app setting {name} holds the value itself"


def vault_purge(res):
    for r in of(res, "azurerm_key_vault"):
        if not r["values"].get("purge_protection_enabled"):
            yield r["address"], "purge_protection_enabled is not true"


def open_storage(res):
    for r in of(res, "azurerm_storage_account"):
        v = r["values"]
        if v.get("allow_nested_items_to_be_public", True):
            yield r["address"], "blobs can be made public"
        elif v.get("min_tls_version", "TLS1_2") not in ("TLS1_2", "TLS1_3"):
            yield r["address"], f"min_tls_version is {v['min_tls_version']}"


def public_sql(res):
    for r in of(res, "azurerm_mssql_server"):
        if r["values"].get("public_network_access_enabled", True):
            yield r["address"], "public_network_access_enabled is true"


def open_admin_ports(res):
    for r in of(res, "azurerm_network_security_rule"):
        v = r["values"]
        if (
            v.get("direction") == "Inbound"
            and v.get("access") == "Allow"
            and v.get("source_address_prefix") in ("*", "0.0.0.0/0", "Internet")
            and str(v.get("destination_port_range")) in ("22", "3389", "*")
        ):
            yield r["address"], f"port {v['destination_port_range']} open to the internet"


def no_telemetry(res):
    for r in of(res, *APPS):
        if "APPLICATIONINSIGHTS_CONNECTION_STRING" not in (r["values"].get("app_settings") or {}):
            yield r["address"], "does not send to Application Insights"


def no_alerts(res):
    if not of(res, "azurerm_monitor_metric_alert", "azurerm_monitor_scheduled_query_rules_alert_v2"):
        yield "environment", "no alert rule in the plan"


def short_backups(res):
    for r in of(res, "azurerm_mssql_database"):
        days = first(r["values"].get("short_term_retention_policy")).get("retention_days", 7)
        if days < 14:
            yield r["address"], f"point-in-time restore keeps {days} days"


def untagged(res):
    for r in of(res, *TAGGED):
        missing = [t for t in ("owner", "cost_center") if t not in (r["values"].get("tags") or {})]
        if missing:
            yield r["address"], "missing tag " + " and ".join(missing)


def literal_pipeline_secret(pipe):
    for name, value in pipe["variables"].items():
        if SECRET_NAME.search(str(name)) and value and not str(value).startswith("$("):
            yield f"variable {name}", "secret written into the pipeline file"


def apply_without_plan(pipe):
    planned = False
    for line in pipe["lines"]:
        low = line.lower()
        if re.search(r"terraform(task\S*)?\s+plan\b", low):
            planned = True
        if re.search(r"terraform(task\S*)?\s+apply\b", low) and (not planned or "-auto-approve" in low):
            yield line.strip(), "applies without applying a reviewed plan file"


def is_deploy_line(line: str) -> bool:
    low = line.lower()
    return bool(re.search(r"terraform(task\S*)?\s+apply\b|az (webapp|functionapp) .*deploy|azurewebapp@|azurefunctionapp@", low))


def deploy_without_environment(pipe):
    if any(is_deploy_line(x) for x in pipe["lines"]) and not any(
        j.get("deployment") and j.get("environment") for j in pipe["jobs"]
    ):
        yield "pipeline", "deploys from an ordinary job, so no environment approval or history applies"


def no_tests(pipe):
    for line in pipe["lines"]:
        if is_deploy_line(line):
            break
        if re.search(r"\b(pytest|dotnet\w*(@\d)?\s+test|npm (run )?test|go test)", line, re.IGNORECASE):
            return
    if any(is_deploy_line(x) for x in pipe["lines"]):
        yield "pipeline", "nothing runs tests before the deploy step"


def stale_restore(ops):
    last = ops.get("last_restore_test")
    if not last:
        yield "service", "a restore has never been tested"
    elif (REVIEW_DATE - date.fromisoformat(last)).days > 180:
        yield "service", f"last restore test was {last}"


def no_owner(ops):
    missing = [label for key, label in (("on_call", "on-call rota"), ("runbook", "runbook")) if not ops.get(key)]
    if missing:
        yield "service", "no " + " and no ".join(missing)


def no_slo(ops):
    if not ops.get("availability_target"):
        yield "service", "no availability target agreed with Product"


def always(_):
    return True


KV = '"@Microsoft.KeyVault(SecretUri=${azurerm_key_vault_secret.db.versionless_id})"'

STANDARDS = [
    Standard("ID-1", "Identity", "high", "plan", "People hold no standing Owner or Contributor on a subscription",
             "One stolen account could change or delete everything in production.",
             "Scope the role to a resource group and grant elevation through PIM.", 1,
             has("azurerm_role_assignment"), broad_roles),
    Standard("ID-2", "Identity", "high", "plan", "Apps sign in to Azure with a managed identity",
             "Without one, the app needs a stored password that someone has to rotate.",
             'identity {\n  type = "SystemAssigned"\n}', 1, has(*APPS), no_identity),
    Standard("SEC-1", "Secrets", "critical", "plan", "Secrets come from Key Vault, never from app settings",
             "Anyone who can read the app configuration or the Terraform state can read the secret.",
             f"app_settings = {{\n  DB_PASSWORD = {KV}\n}}", 1, has(*APPS), plain_secrets),
    Standard("SEC-2", "Secrets", "medium", "plan", "Key Vault has purge protection",
             "A deleted vault can otherwise be purged for good, with every key in it.",
             "purge_protection_enabled = true", 0.5, has("azurerm_key_vault"), vault_purge),
    Standard("NET-1", "Network", "high", "plan", "Storage accounts refuse public blobs and old TLS",
             "One container setting could publish customer documents.",
             'allow_nested_items_to_be_public = false\nmin_tls_version                 = "TLS1_2"', 0.5,
             has("azurerm_storage_account"), open_storage),
    Standard("NET-2", "Network", "high", "plan", "Databases are reachable only over private endpoints",
             "A public endpoint leaves a password as the only barrier.",
             "public_network_access_enabled = false\n# plus an azurerm_private_endpoint for the server", 2,
             has("azurerm_mssql_server"), public_sql),
    Standard("NET-3", "Network", "critical", "plan", "No admin port is open to the internet",
             "Open SSH and RDP are scanned within minutes.",
             'source_address_prefix = "VirtualNetwork"  # or use Azure Bastion', 0.5,
             has("azurerm_network_security_rule"), open_admin_ports),
    Standard("DEL-1", "Delivery", "critical", "pipeline", "No secret is written into a pipeline file",
             "It stays in git history for everyone with read access.",
             "Use a service connection with workload identity federation, or a Key Vault variable group.", 1,
             always, literal_pipeline_secret),
    Standard("DEL-2", "Delivery", "high", "pipeline", "Terraform applies only a reviewed plan",
             "Applying straight from the branch can destroy resources nobody saw in review.",
             "- script: terraform plan -out=tf.plan\n# review stage, then:\n- script: terraform apply tf.plan", 1,
             always, apply_without_plan),
    Standard("DEL-3", "Delivery", "medium", "pipeline", "Production deploys go through a pipeline environment",
             "Environments carry approvals, checks and a record of what shipped.",
             "- deployment: release\n  environment: production\n  strategy:\n    runOnce:\n      deploy:\n        steps: []",
             1, always, deploy_without_environment),
    Standard("DEL-4", "Delivery", "medium", "pipeline", "Tests run before every deploy",
             "Otherwise customers are the first to run the change.",
             "- script: dotnet test   # or pytest, npm test", 2, always, no_tests),
    Standard("OBS-1", "Observability", "medium", "plan", "Every app sends telemetry to Application Insights",
             "An incident cannot be diagnosed from data that was never collected.",
             "APPLICATIONINSIGHTS_CONNECTION_STRING = azurerm_application_insights.main.connection_string", 1,
             has(*APPS), no_telemetry),
    Standard("OBS-2", "Observability", "medium", "plan", "Each environment raises its own alerts",
             "Without them a customer reports the outage.",
             'resource "azurerm_monitor_metric_alert" "errors" {\n  # 5xx rate, routed to the on-call group\n}', 1,
             has(*APPS), no_alerts),
    Standard("OBS-3", "Observability", "medium", "ops", "Each service has an availability target",
             "Reliability work cannot be ranked without one.",
             "Agree a target with Product and alert on the error budget.", 0.5, always, no_slo),
    Standard("OBS-4", "Observability", "medium", "ops", "Each service has an on-call rota and a runbook",
             "At 3 am nobody should be working out who owns it.",
             "Name the rota and write the first page of the runbook.", 1, always, no_owner),
    Standard("DR-1", "Recovery", "high", "plan", "Databases keep at least 14 days of restore points",
             "Data damage is often noticed more than a week later.",
             "short_term_retention_policy {\n  retention_days = 14\n}", 0.5, has("azurerm_mssql_database"), short_backups),
    Standard("DR-2", "Recovery", "high", "ops", "A restore has been tested in the last 180 days",
             "A backup that was never restored is a guess.",
             "Restore into a scratch resource group, time it, record the result.", 2, always, stale_restore),
    Standard("COST-1", "Cost", "low", "plan", "Resources are tagged with owner and cost centre",
             "Spend that has no owner does not get reduced.",
             'tags = {\n  owner       = "team-name"\n  cost_center = "cc-000"\n}', 0.25, has(*TAGGED), untagged),
]
BY_ID = {s.id: s for s in STANDARDS}
