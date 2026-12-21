"""Parametric sizing engine for a data hall. Pure functions of the configuration."""
from __future__ import annotations

import math

STD_GENERATORS_KW = (1000, 1500, 2000, 2500, 3000, 3500)


def extra_units(redundancy: str, n: int) -> int:
    return {"N": 0, "N+1": 1, "N+2": 2, "2N": n}[redundancy]


def derate(ambient_c: float) -> float:
    return 1.0 - 0.01 * max(0.0, ambient_c - 35.0)


def size(cfg: dict) -> dict:
    it_kw = cfg["racks"] * cfg["kw_per_rack"]
    design_kw = it_kw * (1 + cfg["margin_pct"] / 100)
    unit_kw = cfg["cooling_unit_kw"] * derate(cfg["ambient_c"])
    cool_n = math.ceil(design_kw * 1.1 / unit_kw)
    cool_total = cool_n + extra_units(cfg["cooling_redundancy"], cool_n)
    ups_n = math.ceil(design_kw / cfg["ups_module_kw"])
    ups_total = ups_n + extra_units(cfg["power_redundancy"], ups_n)
    gen_need = ups_n * cfg["ups_module_kw"] / 0.8
    gen = next((g for g in STD_GENERATORS_KW if g >= gen_need), None)
    gens = 1 if gen else math.ceil(gen_need / STD_GENERATORS_KW[-1])
    return {
        "it_kw": round(it_kw, 1),
        "design_kw": round(design_kw, 1),
        "cooling_unit_effective_kw": round(unit_kw, 1),
        "cooling_n": cool_n,
        "cooling_units": cool_total,
        "ups_n": ups_n,
        "ups_modules": ups_total,
        "generator_kw": gen or STD_GENERATORS_KW[-1],
        "generators": gens,
    }
