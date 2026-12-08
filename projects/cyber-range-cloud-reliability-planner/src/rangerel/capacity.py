"""Pre-exercise capacity readiness: can the planned ranges be built inside quota, in the zones
that are healthy, before the exercise starts?"""

from __future__ import annotations

import math
from typing import Any

PLAN = {"exercise": "ex-2304", "ranges": 72, "vms_per_range": 6, "vcpu_per_vm": 4, "start": "09:00Z",
        "build_window_min": 30, "ranges_per_wave": 8, "wave_gap_min": 4, "clouds": {
            "aws-us-east": {"quota_vcpu": 1200, "used_vcpu": 480, "zones_up": 3, "warm_vcpu": 96},
            "gcp-us-central": {"quota_vcpu": 1500, "used_vcpu": 520, "zones_up": 3, "warm_vcpu": 96}}}


def readiness(plan: dict[str, Any] | None = None, down_zones: dict[str, int] | None = None, waves: bool = False) -> dict[str, Any]:
    p = plan or PLAN
    down = down_zones or {}
    need_per_range = p["vms_per_range"] * p["vcpu_per_vm"]
    n = p["ranges"]
    split = {}
    clouds = list(p["clouds"])
    for i, c in enumerate(clouds):
        split[c] = n // len(clouds) + (1 if i < n % len(clouds) else 0)
    rows, ok = [], True
    for c, cfg in p["clouds"].items():
        zones = cfg["zones_up"] - down.get(c, 0)
        free = cfg["quota_vcpu"] - cfg["used_vcpu"]
        wave = min(split[c], p["ranges_per_wave"])
        need = (wave if waves else split[c]) * need_per_range
        waves_n = math.ceil(split[c] / p["ranges_per_wave"])
        build_min = (waves_n - 1) * p["wave_gap_min"] + 8 if waves else 8
        fits = need <= free and zones >= 2 and build_min <= p["build_window_min"]
        ok = ok and fits
        rows.append({"cloud": c, "ranges": split[c], "peak_vcpu_needed": need, "free_vcpu": free, "short_by_vcpu": max(0, need - free),
                     "zones_up": zones, "build_minutes": build_min, "ready": fits})
    return {"exercise": p["exercise"], "start": p["start"], "ranges": n, "vcpu_per_range": need_per_range,
            "mode": f"waves of {p['ranges_per_wave']}" if waves else "all at once", "clouds": rows, "ready": ok}
