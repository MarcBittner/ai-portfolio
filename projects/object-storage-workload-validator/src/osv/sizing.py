"""Deterministic workload model: object count, rates, multipart layout, migration window.

Every constant here is an assumption stated in the output, not a measurement of any product.
"""

from __future__ import annotations

import math

from .profile import Profile

PART_MIN_MB = 8
MAX_PARTS = 10_000
LIST_PAGE = 1000
MIGRATION_EFFICIENCY = 0.7
DEFAULT_OBJ_MB = {"ai_training": 64.0, "backup_recovery": 16.0, "media_archive": 100.0, "analytics": 128.0, "app_data": 1.0}


def size(p: Profile, link_gbps: float = 10.0) -> dict:
    obj_mb = p.avg_object_mb or DEFAULT_OBJ_MB[p.pattern]
    cap_mb = p.capacity_tb * 1e6
    objects = int(cap_mb / obj_mb) if cap_mb else 0
    cap_12 = p.capacity_tb * (1 + p.growth_pct / 100)
    part_mb = max(PART_MIN_MB, math.ceil(obj_mb / MAX_PARTS))
    parts = max(1, math.ceil(obj_mb / part_mb))
    out = {
        "capacity_tb": p.capacity_tb, "capacity_tb_12mo": round(cap_12, 1), "avg_object_mb": round(obj_mb, 2),
        "avg_object_assumed": not p.avg_object_mb, "objects": objects, "objects_12mo": int(cap_12 * 1e6 / obj_mb) if cap_12 else 0,
        "multipart": obj_mb >= 100 or "multipart" in p.features, "part_size_mb": part_mb, "parts_per_object": parts,
        "list_pages_full_inventory": math.ceil(objects / LIST_PAGE),
        "assumptions": ["12-month growth defaults to 30% unless the brief states one", f"list pages of {LIST_PAGE} keys",
                        f"bulk transfers reach {int(MIGRATION_EFFICIENCY * 100)}% of the link", "object size defaults by workload pattern when the brief gives none"],
    }
    if p.peak_gbps:
        out["peak_gbps"] = p.peak_gbps
        out["peak_gets_per_s"] = round(p.peak_gbps * 1000 / 8 / obj_mb)
        out["connections_hint"] = max(1, math.ceil(p.peak_gbps / 0.8))
    if p.migration and p.capacity_tb:
        eff = link_gbps * MIGRATION_EFFICIENCY
        days = p.capacity_tb * 8e3 / eff / 86400
        out["migration"] = {"link_gbps": link_gbps, "days": round(days, 1), "copy_requests": objects,
                            "steps": ["inventory the source and freeze a manifest", "bulk copy with the customer's tool and verify ETag or checksum per object",
                                      "delta sync until the delta fits the cutover window", "cut over reads, keep writes dual for a soak period",
                                      "rollback: point clients back at the source; it stays authoritative until sign-off"]}
    if p.restore_hours and (p.restore_tb or p.capacity_tb):
        need_gbps = (p.restore_tb or p.capacity_tb) * 8e3 / (p.restore_hours * 3600)
        out["restore"] = {"hours": p.restore_hours, "needs_gbps": round(need_gbps, 1)}
    return out
