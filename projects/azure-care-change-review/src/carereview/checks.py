"""Safeguard checks. Each cites the HIPAA Security Rule standard and SOC 2 criterion it supports."""

from .terraform import Resource, block, of

DATA_TYPES = ("azurerm_mssql_server", "azurerm_mssql_database", "azurerm_storage_account", "azurerm_key_vault")


def _true(value) -> bool:
    return value is True or value == "true"


def _false(value) -> bool:
    return value is False or value == "false"


def private_network(rs: list[Resource]):
    for r in rs:
        if r.type in ("azurerm_mssql_server", "azurerm_storage_account", "azurerm_key_vault") and not _false(r.body.get("public_network_access_enabled")):
            yield f"{r.address} accepts connections from the public internet"
    for r in of(rs, "azurerm_mssql_firewall_rule"):
        yield f"{r.address} opens the database to {r.body.get('start_ip_address')} - {r.body.get('end_ip_address')}"
    for r in of(rs, "azurerm_storage_account"):
        if _true(r.body.get("allow_nested_items_to_be_public")):
            yield f"{r.address} allows public files"


def encrypted_in_transit(rs):
    wanted = {"azurerm_mssql_server": ("minimum_tls_version", ("1.2", "1.3")), "azurerm_storage_account": ("min_tls_version", ("TLS1_2", "TLS1_3"))}
    for r in rs:
        if r.type in wanted:
            key, allowed = wanted[r.type]
            if str(r.body.get(key)) not in allowed:
                yield f"{r.address}: {key} must be {allowed[0]} or newer"
    for r in of(rs, "azurerm_linux_web_app"):
        if not _true(r.body.get("https_only")):
            yield f"{r.address} accepts plain HTTP"
        if str(block(r.body, "site_config").get("minimum_tls_version")) not in ("1.2", "1.3"):
            yield f"{r.address} allows TLS older than 1.2"


def named_identities(rs):
    for r in of(rs, "azurerm_mssql_server"):
        if not _true(block(r.body, "azuread_administrator").get("azuread_authentication_only")):
            yield f"{r.address} still allows shared SQL passwords"
    for r in of(rs, "azurerm_storage_account"):
        if not _false(r.body.get("shared_access_key_enabled")):
            yield f"{r.address} allows a shared access key"
    for r in of(rs, "azurerm_role_assignment"):
        if r.body.get("role_definition_name") in ("Owner", "Contributor", "User Access Administrator"):
            yield f"{r.address} grants {r.body['role_definition_name']} to the application"


def audit_trail(rs):
    logged = any(
        "care_plans" in str(r.body.get("target_resource_id")) and any(e.get("category") == "SQLSecurityAuditEvents" for e in r.body.get("enabled_log", []))
        for r in of(rs, "azurerm_monitor_diagnostic_setting")
    )
    if not logged:
        yield "the care plan database sends no security audit events to Log Analytics"
    for r in of(rs, "azurerm_log_analytics_workspace"):
        days = r.body.get("retention_in_days", 30)
        if not isinstance(days, int) or days < 365:
            yield f"{r.address} keeps logs {days} days; the team policy is 365"


def secrets_recoverable(rs):
    for r in of(rs, "azurerm_key_vault"):
        if not _true(r.body.get("purge_protection_enabled")):
            yield f"{r.address} can be purged: keys and secrets could be lost for good"


def on_call_is_paged(rs):
    groups = [g for g in of(rs, "azurerm_monitor_action_group") if g.body.get("webhook_receiver")]
    apps = set().union(*(r.regions for r in of(rs, "azurerm_linux_web_app")))
    watched = set().union(*(r.regions for r in of(rs, "azurerm_monitor_metric_alert") if r.body.get("action")))
    if not groups:
        yield "no action group reaches the on-call engineer"
    for region in sorted(apps - watched):
        yield f"the {region} care API has no alert"


def web_firewall(rs):
    policies = of(rs, "azurerm_cdn_frontdoor_firewall_policy")
    if not any(p.body.get("mode") == "Prevention" for p in policies):
        yield "the web firewall is missing or only watching (not blocking)"


def phi_tagged(rs):
    for r in rs:
        if r.type in DATA_TYPES and r.body.get("tags") != "${local.tags}":
            yield f"{r.address} is not tagged as holding protected health information"


CHECKS = (
    ("No path from the public internet to member data", "HIPAA 164.312(a)(1) · SOC 2 CC6.6", private_network),
    ("Member data is encrypted in transit", "HIPAA 164.312(e)(1) · SOC 2 CC6.7", encrypted_in_transit),
    ("Every access is by a named identity", "HIPAA 164.312(d) · SOC 2 CC6.1", named_identities),
    ("Access to care plans is logged and kept", "HIPAA 164.312(b) · SOC 2 CC7.2", audit_trail),
    ("Keys and secrets cannot be destroyed", "HIPAA 164.308(a)(7) · SOC 2 CC6.1", secrets_recoverable),
    ("A failure pages the on-call engineer", "HIPAA 164.308(a)(6) · SOC 2 CC7.3", on_call_is_paged),
    ("Web firewall blocks attacks", "SOC 2 CC6.6", web_firewall),
    ("Member data stores are labelled", "SOC 2 CC6.1", phi_tagged),
)


def run(resources: list[Resource]) -> list[dict]:
    results = []
    for title, cites, check in CHECKS:
        problems = list(check(resources))
        results.append({"title": title, "cites": cites, "passed": not problems, "problems": problems})
    return results
