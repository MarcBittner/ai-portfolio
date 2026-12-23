"""Pipeline rules a change must pass before it can be applied."""

FARGATE_MEMORY = {256: [512, 1024, 2048], 512: list(range(1024, 4097, 1024)), 1024: list(range(2048, 8193, 1024))}
LOG_RETENTION = [1, 3, 5, 7, 14, 30, 60, 90, 120, 150, 180, 365, 400, 545, 731, 1096, 1827]
MIN_LOG_DAYS = 90
MIN_BACKUP_DAYS = 7
HEADROOM = 1.25
# Approximate on-demand Fargate rates in us-east-1, USD per hour.
VCPU_HOUR, GB_HOUR, HOURS = 0.04048, 0.004445, 730


def monthly_cost(s: dict) -> float:
    return round(s["desired_count"] * HOURS * (s["cpu"] / 1024 * VCPU_HOUR + s["memory"] / 1024 * GB_HOUR), 2)


def check(after: dict, alert: dict) -> list[dict]:
    cpu, mem, count = after["cpu"], after["memory"], after["desired_count"]
    logs, backup = after["log_retention_days"], after["database_backup_days"]
    rows = [
        ("Valid Fargate task size", mem in FARGATE_MEMORY.get(cpu, []),
         f"{cpu} CPU units allows {', '.join(map(str, FARGATE_MEMORY.get(cpu, [])))} MiB"),
        ("Log retention meets Security standard", logs in LOG_RETENTION and logs >= MIN_LOG_DAYS,
         f"{logs} days; at least {MIN_LOG_DAYS}, from the values CloudWatch accepts"),
    ]
    if backup >= 0:
        rows.append(("Database backups kept", MIN_BACKUP_DAYS <= backup <= 35,
                     f"{backup} days; between {MIN_BACKUP_DAYS} and 35"))
    rows.append(("At least one task running", count >= 1, f"{count} task(s)"))
    fix = alert["fix"]
    if fix["setting"] == "memory":
        need = int(alert["peak_mib"] * HEADROOM)
        rows.append(("Clears the alert", mem >= need, f"needs {need} MiB: peak {alert['peak_mib']} MiB plus 25% room"))
    else:
        rows.append(("Clears the alert", after[fix["setting"]] >= fix["minimum"],
                     f"{fix['setting']} must be at least {fix['minimum']}"))
    return [{"name": n, "passed": bool(p), "detail": d} for n, p, d in rows]
