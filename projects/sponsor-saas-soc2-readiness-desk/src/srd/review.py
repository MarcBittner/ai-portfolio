from __future__ import annotations

from functools import lru_cache

from . import probes, risk


@lru_cache(maxsize=64)
def _review(defects: frozenset[str], seed: int) -> dict:
    found = probes.run(defects, seed)
    reg = risk.register(found)
    crit = risk.criteria_status(reg)
    passing = sum(c["status"] == "pass" for c in crit)
    return {"system": {"tenants": len(probes.TENANTS), "endpoints": len(probes.ENDPOINTS), "defects": sorted(defects), "seed": seed},
            "register": reg, "criteria": crit, "readiness": {"passing": passing, "total": len(crit)}}


def review(defects: set[str] | frozenset[str], seed: int = 7) -> dict:
    return _review(frozenset(defects), seed)
