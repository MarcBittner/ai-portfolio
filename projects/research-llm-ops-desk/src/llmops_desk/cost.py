"""Per-workload cost attribution, difficulty routing with a cache and batching, and self-hosting economics."""
from .evals import CONFIGS, WORKLOADS, cost_usd, dataset, tier_for
from .models import rng_for

CACHE_HIT = {"filing-qa": 0.34, "earnings-call": 0.22, "screening": 0.08, "entity-extract": 0.41}
BATCH_DISCOUNT = 0.5
BATCHABLE = {"entity-extract", "screening"}
MONTHLY_QUERIES = 600_000


def attribution(cfg: str, cache: bool, batch: bool) -> dict:
    qs = dataset()
    per: dict[str, dict] = {w: {"queries": 0, "usd": 0.0, "small": 0, "cached": 0} for w in WORKLOADS}
    for q in qs:
        w = q["workload"]
        d = per[w]
        d["queries"] += 1
        if cache and rng_for("cache", cfg, q["id"]).random() < CACHE_HIT[w]:
            d["cached"] += 1
            continue
        tier = tier_for(cfg, q["difficulty"])
        c = cost_usd(tier, q) * (BATCH_DISCOUNT if batch and w in BATCHABLE else 1.0)
        d["usd"] += c
        d["small"] += tier == "small"
    scale = MONTHLY_QUERIES / len(qs)
    rows = [{"workload": w, "share_of_queries": round(d["queries"] / len(qs), 2), "cache_hits": d["cached"], "to_small": d["small"],
             "usd_per_query": round(d["usd"] / d["queries"], 5), "usd_per_month": round(d["usd"] * scale)} for w, d in per.items()]
    return {"config": cfg, "label": CONFIGS[cfg]["label"], "cache": cache, "batch": batch, "rows": rows,
            "usd_per_month": sum(r["usd_per_month"] for r in rows)}


def selfhost(gpu_usd_hour: float = 2.2, tokens_per_s: float = 2400, utilisation: float = 0.45, monthly_mtok: float = 1500.0,
             api_usd_per_mtok: float = 1.4, gpus: int = 1) -> dict:
    hours = 730
    monthly_gpu = gpu_usd_hour * hours * gpus
    capacity_mtok = tokens_per_s * gpus * utilisation * hours * 3600 / 1e6
    served = min(monthly_mtok, capacity_mtok)
    overflow = max(0.0, monthly_mtok - capacity_mtok)
    self_total = monthly_gpu + overflow * api_usd_per_mtok
    api_total = monthly_mtok * api_usd_per_mtok
    breakeven = monthly_gpu / api_usd_per_mtok
    return {
        "inputs": {"gpu_usd_hour": gpu_usd_hour, "tokens_per_s": tokens_per_s, "utilisation": utilisation, "monthly_mtok": monthly_mtok,
                   "api_usd_per_mtok": api_usd_per_mtok, "gpus": gpus},
        "capacity_mtok_month": round(capacity_mtok), "served_on_gpu_mtok": round(served), "overflow_to_api_mtok": round(overflow),
        "self_hosted_usd_month": round(self_total), "api_only_usd_month": round(api_total),
        "effective_usd_per_mtok_on_gpu": round(monthly_gpu / capacity_mtok, 3) if capacity_mtok else None,
        "breakeven_mtok_month": round(breakeven),
        "verdict": "self-hosting is cheaper at this volume" if self_total < api_total else "stay on the API at this volume",
    }
