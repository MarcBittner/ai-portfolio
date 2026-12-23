import math

# size_gb and restore rates are assumptions of the invented estate, not measurements.
DATABASES = [
    {"key": "ledger", "name": "Wallet ledger", "system": "SQL Server", "holds": "Balances and every money movement",
     "rpo": 5, "rto": 60, "interval": 15, "size_gb": 900, "gb_per_min": 12,
     "method": "Nightly full backup plus transaction log backups", "replay": 0.4},
    {"key": "profiles", "name": "Player profiles", "system": "MongoDB", "holds": "Accounts, limits, self-exclusion",
     "rpo": 15, "rto": 60, "interval": 5, "size_gb": 300, "gb_per_min": 8,
     "method": "Snapshots plus oplog archive", "replay": 0.3},
    {"key": "warehouse", "name": "Reporting warehouse", "system": "Snowflake", "holds": "Partner and compliance reports",
     "rpo": 60, "rto": 240, "interval": 60, "size_gb": 4000, "gb_per_min": 40,
     "method": "Replication to a second region", "replay": 0.1},
    {"key": "lake", "name": "Raw data lake", "system": "Data lake", "holds": "Every feed file as received",
     "rpo": 240, "rto": 480, "interval": 360, "size_gb": 6000, "gb_per_min": 25,
     "method": "Cross-region copy of new files", "replay": 0.0},
]


def plan(db: dict, interval: int, minute: int) -> dict:
    """Server lost `minute` minutes after midnight; restore from the last copy taken off the server."""
    last = minute // interval * interval
    lost = minute - last
    worst = interval
    restore = math.ceil(db["size_gb"] / db["gb_per_min"] + last * db["replay"] / 10)
    return {
        "key": db["key"], "name": db["name"], "system": db["system"], "holds": db["holds"], "method": db["method"],
        "interval": interval, "rpo": db["rpo"], "rto": db["rto"],
        "recover_to": last, "lost": lost, "worst_lost": worst, "restore": restore,
        "rpo_met": worst <= db["rpo"], "rto_met": restore <= db["rto"],
    }


def drill(minute: int, intervals: dict[str, int]) -> list[dict]:
    return [plan(db, intervals.get(db["key"]) or db["interval"], minute) for db in DATABASES]
