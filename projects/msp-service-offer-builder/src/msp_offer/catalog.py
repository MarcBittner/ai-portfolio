"""Tier definitions and unit economics for a managed backup and cyber-recovery service.
All figures are synthetic planning inputs, not any vendor's list prices."""
from __future__ import annotations

TIERS = [
    {"name": "Bronze", "rpo_h": 24, "rto_h": 24, "retention_d": 30, "immutable": False, "offsite": False,
     "restore_test_days": 365, "isolated_recovery": False, "dedupe": 2.0, "margin": 0.30, "tb_cost": 18.0,
     "ops_h_per_tb": 0.4},
    {"name": "Silver", "rpo_h": 4, "rto_h": 8, "retention_d": 90, "immutable": True, "offsite": True,
     "restore_test_days": 180, "isolated_recovery": False, "dedupe": 2.5, "margin": 0.38, "tb_cost": 24.0,
     "ops_h_per_tb": 0.7},
    {"name": "Gold", "rpo_h": 1, "rto_h": 2, "retention_d": 365, "immutable": True, "offsite": True,
     "restore_test_days": 90, "isolated_recovery": True, "dedupe": 3.0, "margin": 0.45, "tb_cost": 31.0,
     "ops_h_per_tb": 1.1},
]
LABOUR_RATE = 85.0
PER_WORKLOAD_FEE = {"Bronze": 4.0, "Silver": 7.0, "Gold": 12.0}
DIY_COST_PER_TB = 140.0
SOVEREIGN_UPLIFT = 0.12
COMPLIANCE = {
    "GDPR": {"needs": ["sovereign_region", "retention_policy"], "note": "data stays in an EU region, retention is written down"},
    "HIPAA": {"needs": ["immutable", "restore_test"], "note": "backups cannot be altered, restores are proven on a schedule"},
    "SOC2": {"needs": ["restore_test", "retention_policy"], "note": "restore evidence is produced on a fixed cadence"},
}
