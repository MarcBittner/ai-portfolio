"""Rough monthly planning figures in USD, for comparing two versions of the platform. Not a quote."""

from .terraform import of

PLAN_PER_WORKER = {"P0v3": 62, "P1v3": 124, "P2v3": 248, "P3v3": 496}
SQL_PER_REPLICA = {"GP_Gen5_2": 370, "BC_Gen5_2": 1000, "BC_Gen5_4": 2000}
STORAGE_PER_TB = {"LRS": 21, "ZRS": 26, "GRS": 42, "GZRS": 47, "RAGRS": 52, "RAGZRS": 59}
RECORDS_TB = 5
LOG_GB_PER_MONTH = 150


def estimate(rs) -> dict[str, int]:
    plans = sum(PLAN_PER_WORKER.get(r.body.get("sku_name"), 124) * int(r.body.get("worker_count", 1)) * len(r.regions) for r in of(rs, "azurerm_service_plan"))
    replicas = 2 if of(rs, "azurerm_mssql_failover_group") else 1
    database = sum(SQL_PER_REPLICA.get(r.body.get("sku_name"), 1000) * replicas for r in of(rs, "azurerm_mssql_database"))
    storage = sum(STORAGE_PER_TB.get(r.body.get("account_replication_type"), 26) * RECORDS_TB for r in of(rs, "azurerm_storage_account"))
    logs = 0
    for r in of(rs, "azurerm_log_analytics_workspace"):
        days = r.body.get("retention_in_days", 30)
        logs += round(LOG_GB_PER_MONTH * 2.76 + LOG_GB_PER_MONTH * 0.10 * max((days if isinstance(days, int) else 30) - 31, 0) / 30)
    return {"App Service plans": plans, "SQL database": database, "Records storage": storage, "Front Door and firewall": 330 if of(rs, "azurerm_cdn_frontdoor_profile") else 0, "Log Analytics": logs}
