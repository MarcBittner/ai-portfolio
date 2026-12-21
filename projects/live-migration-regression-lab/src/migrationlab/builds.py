from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Build:
    id: str
    label: str
    clear_before_copy: bool
    quiesce_before_final: bool
    dirty_tracking: str
    sync_ms_per_gib: float
    device_state_ms: float
    stall_prob: float
    stall_ms: float


BUILDS = [
    Build("el8-4.18.0-305", "RHEL 8.4 kernel", False, False, "bitmap scan", 9.0, 14.0, 0.06, 38.0),
    Build("el8-4.18.0-513", "RHEL 8.9 kernel", True, False, "bitmap scan", 9.0, 11.0, 0.05, 31.0),
    Build("el9-5.14.0-70", "RHEL 9.0 kernel", True, False, "manual protect", 3.2, 9.0, 0.03, 22.0),
    Build("el9-5.14.0-362", "RHEL 9.3 kernel", True, True, "manual protect", 3.2, 6.5, 0.02, 17.0),
    Build("mainline-6.6", "mainline 6.6", True, True, "dirty ring", 0.4, 5.0, 0.01, 6.0),
]
BY_ID = {b.id: b for b in BUILDS}
