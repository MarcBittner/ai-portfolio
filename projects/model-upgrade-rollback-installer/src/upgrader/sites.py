"""Synthetic customer environments, releases and injectable faults."""

from __future__ import annotations

SITES = {
    "regional": {
        "name": "Regional hospital",
        "blurb": "Their lab feed reports creatinine in µmol/L, not mg/dL. The release's own test cohort cannot see that.",
        "installed": "1.4.2", "patients": 20000, "creatinine_unit": "umol/L", "worker_gb": 16, "chunk": 5000,
    },
    "academic": {
        "name": "Academic medical center",
        "blurb": "A well prepared cluster. The upgrade should simply work.",
        "installed": "1.4.2", "patients": 12000, "creatinine_unit": "mg/dL", "worker_gb": 32, "chunk": 4000,
    },
    "network": {
        "name": "Multi-hospital network",
        "blurb": "60,000 patients on small workers. The first backfill batch will not fit in memory.",
        "installed": "1.4.2", "patients": 60000, "creatinine_unit": "mg/dL", "worker_gb": 8, "chunk": 20000,
    },
    "behind": {
        "name": "Clinic group, two releases behind",
        "blurb": "Still on 1.3. This release only upgrades from 1.4.",
        "installed": "1.3.0", "patients": 6000, "creatinine_unit": "mg/dL", "worker_gb": 16, "chunk": 3000,
    },
}

RELEASE = {
    "version": "1.5.0",
    "upgrades_from": ("1.4.",),
    "gb_per_thousand_rows": 0.6,
    "latency_budget_ms": 400,
    "max_mean_shift": 0.03,
    "max_high_risk_change": 5.0,
    # Expand only: the old version must keep working against the migrated schema, or there is no way back.
    "migration": ["ALTER TABLE scores ADD COLUMN top_factor TEXT", "CREATE TABLE backfill_checkpoint (version TEXT PRIMARY KEY, last_id INTEGER NOT NULL)"],
    "rollback": ["DROP TABLE backfill_checkpoint", "ALTER TABLE scores DROP COLUMN top_factor"],
}

FAULTS = {
    "none": "No injected fault",
    "tampered": "Bundle altered in transit",
    "destructive": "Release drops a column",
    "not_ready": "New version never becomes ready",
    "slow": "New version is too slow on their hardware",
}
