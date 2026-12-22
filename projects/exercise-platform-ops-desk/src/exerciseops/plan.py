"""Checks a Terraform plan in the `terraform show -json` shape."""

ADMIN_PORTS = (22, 3389)
STATEFUL = ("aws_db_instance", "aws_rds_cluster", "aws_s3_bucket", "google_sql_database_instance",
            "azurerm_postgresql_flexible_server")


def _open_admin_port(after: dict) -> bool:
    cidrs = list(after.get("cidr_blocks") or []) + list(after.get("source_ranges") or [])
    rules = after.get("ingress") or [after]
    for rule in rules:
        sources = cidrs + list(rule.get("cidr_blocks") or [])
        if "0.0.0.0/0" not in sources:
            continue
        low, high = rule.get("from_port"), rule.get("to_port")
        if low is None or high is None:
            continue
        if low == 0 and high == 0:
            return True
        if any(low <= p <= high for p in ADMIN_PORTS):
            return True
    return False


def check(plan: dict) -> list[dict]:
    changes = plan.get("resource_changes")
    if not isinstance(changes, list) or not changes:
        raise ValueError("Not a Terraform plan: expected a non-empty resource_changes list")
    findings = []
    for item in changes:
        try:
            address, kind = str(item["address"]), str(item["type"])
            actions = item["change"]["actions"]
            after = item["change"].get("after") or {}
            if "delete" in actions and kind in STATEFUL:
                findings.append({"resource": address, "finding": "Deletes or replaces a data store"})
            if "delete" not in actions or "create" in actions:
                if ("security_group" in kind or "firewall" in kind) and after.get("type", "ingress") == "ingress" \
                        and _open_admin_port(after):
                    findings.append({"resource": address, "finding": "Opens an admin port to the whole internet"})
                if after.get("encrypted") is False or after.get("storage_encrypted") is False:
                    findings.append({"resource": address, "finding": "Storage is not encrypted"})
        except (KeyError, TypeError, AttributeError) as exc:
            raise ValueError("Each resource change needs address, type and change.actions") from exc
    return findings
