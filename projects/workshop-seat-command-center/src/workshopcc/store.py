"""Invented estate for one field engineering team, held in an in-memory SQLite database."""

import sqlite3
from datetime import date, timedelta

AS_OF = date(2026, 12, 18)
MONTH_START = AS_OF.replace(day=1)
MONTH_END = date(2026, 12, 31)

BUDGETS = {
    "Snowflake": 11500,
    "Databricks": 5000,
    "Redshift": 2500,
    "BigQuery": 1500,
    "AWS": 4000,
    "Azure": 2500,
    "GCP": 2000,
}

# platform, resource, owner tag, usual USD per day
RESOURCES = [
    ("Snowflake", "WH_FE_DEMO", "shared demos", 110),
    ("Snowflake", "WH_SUMMIT_REHEARSAL", "summit rehearsal", 40),
    ("Snowflake", "WH_POC_RETAIL", "retail proof of concept", 55),
    ("Databricks", "poc-lakehouse-cluster", "manufacturing proof of concept", 140),
    ("Redshift", "demo-ra3-cluster", "shared demos", 70),
    ("BigQuery", "demo-reservation", "shared demos", 35),
    ("AWS", "cdc-source-oracle", "replication demos", 105),
    ("Azure", "sap-source-vm", "ERP source demos", 62),
    ("GCP", "workshop-gke", "workshops", 48),
]
SPIKE_RESOURCE = "WH_SUMMIT_REHEARSAL"
SPIKE_FROM = date(2026, 12, 11)
SPIKE_DAILY = 610

# user, platform, kind, admin, mfa, employment, idle days, key age days, seat expiry
ACCOUNTS = [
    ("priya.n", "AWS", "person", 1, 1, "active", 1, 40, None),
    ("tom.w", "AWS", "person", 1, 0, "active", 3, 30, None),
    ("tom.w", "Snowflake", "person", 0, 1, "active", 2, None, None),
    ("dana.k", "Snowflake", "person", 1, 1, "left company", 34, None, None),
    ("dana.k", "Databricks", "person", 0, 1, "left company", 34, None, None),
    ("li.chen", "Azure", "person", 1, 1, "active", 118, None, None),
    ("li.chen", "GCP", "person", 0, 1, "active", 4, 20, None),
    ("sam.o", "BigQuery", "person", 0, 1, "active", 6, None, None),
    ("ravi.s", "Redshift", "person", 1, 1, "active", 2, None, None),
    ("svc_demo_loader", "AWS", "service", 0, 0, "active", 1, 212, None),
    ("svc_n8n", "GCP", "service", 0, 0, "active", 0, 45, None),
    ("LAB_OCT_017", "Snowflake", "workshop seat", 0, 0, "active", 61, None, "2026-10-23"),
    ("LAB_OCT_018", "Snowflake", "workshop seat", 0, 0, "active", 61, None, "2026-10-23"),
    ("LAB_NOV_004", "Snowflake", "workshop seat", 0, 0, "active", 29, None, "2026-11-20"),
    ("LAB_DEC_001", "Snowflake", "workshop seat", 0, 0, "active", 0, None, "2026-12-22"),
]


def connect() -> sqlite3.Connection:
    db = sqlite3.connect(":memory:", check_same_thread=False)
    db.executescript(
        """
        CREATE TABLE spend (day TEXT, platform TEXT, resource TEXT, purpose TEXT, usd REAL);
        CREATE TABLE accounts (
            id INTEGER PRIMARY KEY, user TEXT, platform TEXT, kind TEXT, admin INTEGER,
            mfa INTEGER, employment TEXT, idle_days INTEGER, key_age_days INTEGER,
            seat_expires TEXT);
        CREATE TABLE fixed (account_id INTEGER, rule TEXT, PRIMARY KEY (account_id, rule));
        CREATE TABLE changes (resource TEXT PRIMARY KEY);
        CREATE TABLE workshops (name TEXT PRIMARY KEY, seats INTEGER, region TEXT, usd REAL);
        """
    )
    day = MONTH_START
    while day <= AS_OF:
        weekend = 0.35 if day.weekday() >= 5 else 1.0
        for platform, resource, purpose, usual in RESOURCES:
            usd = usual * weekend
            if resource == SPIKE_RESOURCE and day >= SPIKE_FROM:
                usd = SPIKE_DAILY
            db.execute(
                "INSERT INTO spend VALUES (?,?,?,?,?)",
                (day.isoformat(), platform, resource, purpose, round(usd, 2)),
            )
        day += timedelta(days=1)
    db.executemany(
        "INSERT INTO accounts (user, platform, kind, admin, mfa, employment, idle_days,"
        " key_age_days, seat_expires) VALUES (?,?,?,?,?,?,?,?,?)",
        ACCOUNTS,
    )
    db.commit()
    return db
