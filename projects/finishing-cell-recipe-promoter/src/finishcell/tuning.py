from __future__ import annotations

from statistics import mean

from .data import ACCEPTANCE, PLATFORM


def verdict(material: str, recipe: dict, ra: list[float]) -> dict:
    acc = ACCEPTANCE[material]
    if len(ra) < acc["min_parts"]:
        return {"verdict": "insufficient", "n": len(ra), "reason": f"{len(ra)} parts measured, {acc['min_parts']} needed before a verdict"}
    worst = max(ra)
    ok = worst <= acc["ra_max_um"]
    return {"verdict": "pass" if ok else "fail", "n": len(ra), "mean_ra": round(mean(ra), 2), "worst_ra": worst,
            "limit": acc["ra_max_um"],
            "reason": "every part is inside the limit" if ok else f"worst part {worst} is over the {acc['ra_max_um']} limit"}


def delta(material: str, recipe: dict) -> dict:
    base = PLATFORM[material]
    return {k: recipe[k] - base[k] for k in base if recipe[k] != base[k]}
