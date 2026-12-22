"""Invented, deterministic telemetry in five-minute buckets, plus the burn-rate maths."""

from dataclasses import dataclass, field

BUCKET_MIN = 5
WINDOW_BUCKETS = 28 * 24 * 60 // BUCKET_MIN
REQUESTS = 1200
BASE_ERRORS = (0, 0, 1, 0, 0, 1, 0, 0, 0, 0)  # about 0.02 percent of requests
BASE_SLOW = (4, 5, 3, 6, 4, 5, 3, 4)


@dataclass
class Bucket:
    total: int
    errors: dict[str, int] = field(default_factory=dict)
    slow: int = 0

    def bad(self, sli: str) -> int:
        return self.slow if sli == "latency" else sum(self.errors.values())


def normal(index: int) -> Bucket:
    errors = BASE_ERRORS[index % len(BASE_ERRORS)]
    step = ("sign_in", "account_summary", "recent_activity")[index % 3]
    return Bucket(REQUESTS, {step: errors} if errors else {},
                  BASE_SLOW[index % len(BASE_SLOW)])


def history() -> list[Bucket]:
    buckets = [normal(i) for i in range(WINDOW_BUCKETS)]
    # One earlier bad day, so the budget is not untouched.
    for i in range(2000, 2012):
        buckets[i] = Bucket(REQUESTS, {"account_summary": 190}, 60)
    return buckets


def error_ratio(buckets: list[Bucket], sli: str, minutes: int) -> float:
    tail = buckets[-max(1, minutes // BUCKET_MIN):]
    total = sum(b.total for b in tail)
    return sum(b.bad(sli) for b in tail) / total if total else 0.0


def burn_rate(buckets: list[Bucket], objective: dict, minutes: int) -> float:
    allowed = 1 - objective["target"] / 100
    return error_ratio(buckets, objective["sli"], minutes) / allowed


def budget(buckets: list[Bucket], objective: dict) -> dict:
    tail = buckets[-WINDOW_BUCKETS:]
    total = sum(b.total for b in tail)
    bad = sum(b.bad(objective["sli"]) for b in tail)
    allowed = total * (1 - objective["target"] / 100)
    return {
        "compliance": round(100 * (1 - bad / total), 3),
        "budget_used_percent": round(100 * bad / allowed, 1),
        "budget_remaining_percent": round(100 * (1 - bad / allowed), 1),
    }


def alerts(buckets: list[Bucket], spec: dict) -> list[dict]:
    """Multiwindow burn alerts: both the long and the short window must be over."""
    out = []
    for o in spec["objectives"]:
        for rule in spec["burn_alerts"]:
            long = burn_rate(buckets, o, rule["long_minutes"])
            short = burn_rate(buckets, o, rule["short_minutes"])
            if long >= rule["factor"] and short >= rule["factor"]:
                out.append({
                    "objective": o["id"], "rule": rule["name"], "action": rule["action"],
                    "long_burn": round(long, 1), "short_burn": round(short, 1),
                    "factor": rule["factor"],
                })
                break
    return out


def worst_step(buckets: list[Bucket], minutes: int = 30) -> str | None:
    totals: dict[str, int] = {}
    for b in buckets[-max(1, minutes // BUCKET_MIN):]:
        for step, n in b.errors.items():
            totals[step] = totals.get(step, 0) + n
    return max(totals, key=totals.get) if totals else None
