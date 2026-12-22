"""Four invented product teams of a multi-tenant SaaS company, written as real input formats."""

import json

SUB = "/subscriptions/00000000-0000-0000-0000-000000000000"
INSIGHTS = "InstrumentationKey=00000000-0000-0000-0000-000000000000"
VAULT_REF = "@Microsoft.KeyVault(SecretUri=https://kv-example.vault.azure.net/secrets/db)"


def res(rtype: str, label: str, **values) -> dict:
    return {"address": f"{rtype}.{label}", "type": rtype, "name": label, "values": values}


def plan_json(resources: list[dict]) -> str:
    return json.dumps({"format_version": "1.2", "planned_values": {"root_module": {"resources": resources}}}, indent=2)


def environment(slug: str, *, identity=True, vault_secret=True, telemetry=True, alerts=True, private_db=True,
                retention=14, private_blobs=True, purge=True, tags=True, broad_role=False, open_ssh=False) -> str:
    tag = {"owner": slug, "cost_center": "cc-100"} if tags else {"owner": slug}
    settings = {"DB_PASSWORD": VAULT_REF if vault_secret else "example-not-a-real-password"}
    if telemetry:
        settings["APPLICATIONINSIGHTS_CONNECTION_STRING"] = INSIGHTS
    app = {"name": f"app-{slug}-prod", "app_settings": settings, "tags": tag}
    if identity:
        app["identity"] = [{"type": "SystemAssigned"}]
    out = [
        res("azurerm_linux_web_app", "api", **app),
        res("azurerm_key_vault", "main", name=f"kv-{slug}", purge_protection_enabled=purge, tags=tag),
        res("azurerm_storage_account", "files", name=f"st{slug}", min_tls_version="TLS1_2",
            allow_nested_items_to_be_public=not private_blobs, tags=tag),
        res("azurerm_mssql_server", "main", name=f"sql-{slug}", public_network_access_enabled=not private_db, tags=tag),
        res("azurerm_mssql_database", "main", name=f"db-{slug}", tags=tag,
            short_term_retention_policy=[{"retention_days": retention}]),
        res("azurerm_role_assignment", "team", role_definition_name="Contributor" if broad_role else "Reader",
            principal_type="Group", scope=SUB if broad_role else f"{SUB}/resourceGroups/rg-{slug}"),
        res("azurerm_network_security_rule", "admin", direction="Inbound", access="Allow",
            source_address_prefix="*" if open_ssh else "VirtualNetwork", destination_port_range="22"),
    ]
    if alerts:
        out.append(res("azurerm_monitor_metric_alert", "errors", name=f"alert-{slug}-5xx"))
    return plan_json(out)


GOOD_PIPELINE = """\
trigger: [main]
variables:
  - group: kv-release
stages:
  - stage: verify
    jobs:
      - job: test
        steps:
          - script: dotnet test
          - script: terraform plan -out=tf.plan
  - stage: release
    jobs:
      - deployment: release
        environment: production
        strategy:
          runOnce:
            deploy:
              steps:
                - script: terraform apply tf.plan
"""

DIRECT_PIPELINE = """\
trigger: [main]
variables:
  ARM_CLIENT_SECRET: example-not-a-real-secret
steps:
  - script: dotnet build
  - script: terraform apply -auto-approve
  - task: AzureWebApp@1
"""

UNTESTED_PIPELINE = """\
trigger: [main]
jobs:
  - job: release
    steps:
      - script: terraform plan -out=tf.plan
      - script: terraform apply tf.plan
"""

TEAMS = [
    {"name": "Quoting", "what": "Builds priced quotes for customers",
     "plan": environment("quoting", identity=False, vault_secret=False, private_db=False, retention=7,
                         broad_role=True, tags=False),
     "pipeline": DIRECT_PIPELINE,
     "ops": {"monthly_cost": 14200, "on_call": True, "runbook": False, "availability_target": None,
             "last_restore_test": None}},
    {"name": "Documents", "what": "Renders contracts and proposals",
     "plan": environment("documents", private_blobs=False, telemetry=False, alerts=False, purge=False),
     "pipeline": UNTESTED_PIPELINE,
     "ops": {"monthly_cost": 9800, "on_call": False, "runbook": False, "availability_target": "99.9%",
             "last_restore_test": "2025-09-14"}},
    {"name": "Integrations", "what": "Connects customer CRM and billing systems",
     "plan": environment("integrations", vault_secret=False, open_ssh=True, retention=7),
     "pipeline": UNTESTED_PIPELINE,
     "ops": {"monthly_cost": 6100, "on_call": True, "runbook": True, "availability_target": None,
             "last_restore_test": "2026-03-02"}},
    {"name": "Customer portal", "what": "Where customers sign in and approve",
     "plan": environment("portal"),
     "pipeline": GOOD_PIPELINE,
     "ops": {"monthly_cost": 7400, "on_call": True, "runbook": True, "availability_target": "99.9%",
             "last_restore_test": "2026-04-20"}},
]

SAMPLES = {
    "risky-plan": {"kind": "plan", "label": "Terraform plan with problems",
                   "text": environment("reports", vault_secret=False, open_ssh=True, tags=False)},
    "clean-plan": {"kind": "plan", "label": "Terraform plan that passes", "text": environment("reports")},
    "risky-pipeline": {"kind": "pipeline", "label": "Azure pipeline with problems", "text": DIRECT_PIPELINE},
    "clean-pipeline": {"kind": "pipeline", "label": "Azure pipeline that passes", "text": GOOD_PIPELINE},
}
