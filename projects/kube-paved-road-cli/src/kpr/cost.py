"""Monthly cost report and the price of each availability tier."""
from dataclasses import replace

from kpr.checks import load_replicas, replicas
from kpr.platform import AVAILABILITY, CROSS_ZONE, MIN_REPLICAS, PLATFORM_OVERHEAD, PRICE, TEAMS
from kpr.spec import Spec


def monthly(s: Spec, n: int | None = None) -> dict:
    n = replicas(s) if n is None else n
    lines = [
        ("CPU", n * s.cpu * PRICE["cpu_core"]),
        ("Memory", n * s.memory_gb * PRICE["memory_gb"]),
        ("GPU", n * s.gpus * PRICE["gpu"]),
        ("Load balancer", PRICE["lb_public" if s.exposure == "public" else "lb_internal"]),
        ("Metrics and logs", n * PRICE["telemetry_replica"]),
    ]
    compute = sum(v for k, v in lines if k in ("CPU", "Memory", "GPU"))
    lines.append(("Cross-zone traffic", compute * CROSS_ZONE if n > 1 else 0.0))
    lines.append(("Platform overhead share", compute * PLATFORM_OVERHEAD))
    lines = [{"item": k, "usd": round(v)} for k, v in lines if round(v)]
    return {"replicas": n, "lines": lines, "total": sum(x["usd"] for x in lines)}


def tiers(s: Spec) -> list[dict]:
    out = []
    for a in AVAILABILITY:
        n = max(MIN_REPLICAS[a], load_replicas(s))
        out.append({
            "availability": a,
            "downtime_min": round((100 - a) / 100 * 30 * 24 * 60, 1),
            "replicas": n,
            "usd": monthly(replace(s, availability=a), n)["total"],
            "offered": a <= 99.95,
            "chosen": a == s.availability,
        })
    return out


def capacity(s: Spec) -> dict:
    t, n = TEAMS[s.team], replicas(s)
    return {"team": s.team, "cpu_needed": round(n * s.cpu, 2), "cpu_free": t["cpu_quota"] - t["cpu_used"],
            "gpu_needed": n * s.gpus, "gpu_free": t["gpu_quota"] - t["gpu_used"]}


def report(s: Spec) -> str:
    m = monthly(s)
    rows = "\n".join(f"| {x['item']} | ${x['usd']:,} |" for x in m["lines"])
    tier = "\n".join(
        f"| {t['availability']}% | {t['downtime_min']} | {t['replicas']} | ${t['usd']:,} |{' (chosen)' if t['chosen'] else ''}"
        f"{'' if t['offered'] else ' needs multi-region'}" for t in tiers(s))
    return (f"# Monthly cost: {s.name} ({m['replicas']} replicas)\n\n| item | USD |\n|---|---|\n{rows}\n| **Total** | **${m['total']:,}** |\n\n"
            f"## Price of availability\n\n| target | downtime min / 30 days | replicas | USD / month |\n|---|---|---|---|\n{tier}\n\n"
            "Synthetic unit prices; the shape of the tradeoff is the point.\n")
