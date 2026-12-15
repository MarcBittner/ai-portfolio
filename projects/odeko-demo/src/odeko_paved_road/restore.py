"""Simulated restore drill: an RDS snapshot restored into staging, timed against a target."""

from __future__ import annotations

TARGET_MINUTES = 20
OVERHEAD_MINUTES = 4.0
GB_PER_MINUTE = 10.0
SNAPSHOTS = {"seeded": 120, "oversized": 400}
CADENCE_DAYS = 90


def drill(snapshot: str = "seeded") -> dict:
    gb = SNAPSHOTS[snapshot]
    minutes = round(OVERHEAD_MINUTES + gb / GB_PER_MINUTE, 1)
    return {
        "simulated": True, "snapshot": snapshot, "snapshot_gb": gb,
        "target_minutes": TARGET_MINUTES, "restore_minutes": minutes,
        "result": "pass" if minutes <= TARGET_MINUTES else "fail",
        "cadence_days": CADENCE_DAYS,
    }
