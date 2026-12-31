"""Credential age, pipeline SLA and spend per workload, on made-up records."""

CREDENTIALS = [
    ("crm-api-key", "Key Vault secret", 47, True),
    ("reservations-sql-password", "Key Vault secret", 212, True),
    ("sp-ingest-oauth-secret", "service principal secret", 131, True),
    ("bi-tool-access-token", "personal access token in a notebook", 388, False),
    ("ad-platform-token", "Key Vault secret", 64, True),
]
PIPELINE_RUNS = {
    "bookings_to_gold": ("06:00", ["05:21", "05:34", "05:18", "06:47", "05:29", "05:40", "05:25"]),
    "finance_close": ("07:00", ["06:10", "06:05", "06:22", "06:18", "06:09", "06:31", "06:12"]),
    "marketing_audiences": ("08:00", ["07:52", "08:14", "07:49", "08:26", "07:58", "07:55", "08:03"]),
}
WORKLOADS = [
    ("nightly ETL", "job cluster", 6400, 0.12),
    ("BI warehouse", "SQL warehouse, no auto-stop", 9100, 0.58),
    ("data science", "all-purpose cluster", 5200, 0.71),
    ("audience refresh", "job cluster", 1500, 0.08),
]


def report(max_age=90, idle_limit=0.3):
    credentials = []
    for name, kind, age, in_vault in CREDENTIALS:
        problems = []
        if age > max_age:
            problems.append(f"{age - max_age} days past rotation")
        if not in_vault:
            problems.append("plaintext, outside Key Vault")
        credentials.append({"name": name, "kind": kind, "age_days": age, "problems": problems})
    pipelines = []
    for name, (sla, runs) in PIPELINE_RUNS.items():
        late = [t for t in runs if t > sla]
        pipelines.append({"name": name, "sla": sla, "runs": len(runs), "late": late,
                          "met_percent": round(100 * (len(runs) - len(late)) / len(runs))})
    workloads = []
    for name, compute, cost, idle in WORKLOADS:
        saving = round(cost * (idle - idle_limit)) if idle > idle_limit else 0
        workloads.append({"name": name, "compute": compute, "usd_month": cost, "idle_percent": round(idle * 100),
                          "saving_usd": saving})
    return {"max_age": max_age, "idle_percent_limit": round(idle_limit * 100), "credentials": credentials,
            "pipelines": pipelines, "workloads": workloads, "saving_usd": sum(w["saving_usd"] for w in workloads)}
