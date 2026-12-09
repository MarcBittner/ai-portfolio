"""The team that owns the product: a 90-day scorecard, on-call load and an MVP cut. All figures are invented."""

# month: (deploys, changes that failed, minutes to restore per incident, pages, pages needing no action, roadmap items due, done)
MONTHS = {
    "Month 1": (22, 4, [95, 140, 60], 61, 38, 6, 3),
    "Month 2": (31, 4, [70, 45], 40, 19, 6, 5),
    "Month 3": (38, 3, [35, 40], 22, 6, 7, 6),
}
ONCALL = {"Engineer A": 9, "Engineer B": 6, "Engineer C": 4, "Engineer D": 3}
TARGETS = {"change_failure_pct": 10, "restore_minutes": 60, "noisy_page_pct": 30, "roadmap_pct": 80}

# item, customer value 1-5, effort in engineer-weeks, needs
BACKLOG = [
    ("Ingest scanner and exploit results", 5, 4, []),
    ("Fix-now / can-wait verdicts with evidence", 5, 3, ["Ingest scanner and exploit results"]),
    ("Board and auditor export", 4, 2, ["Fix-now / can-wait verdicts with evidence"]),
    ("Attack-path view", 4, 6, ["Ingest scanner and exploit results"]),
    ("Ticketing system sync", 3, 4, ["Fix-now / can-wait verdicts with evidence"]),
    ("Custom scoring weights per customer", 2, 5, ["Fix-now / can-wait verdicts with evidence"]),
]


def scorecard() -> list[dict]:
    out = []
    for month, (deploys, failed, restores, pages, noise, due, done) in MONTHS.items():
        m = {"month": month, "deploys": deploys, "change_failure_pct": round(100 * failed / deploys),
             "restore_minutes": round(sum(restores) / len(restores)), "noisy_page_pct": round(100 * noise / pages),
             "roadmap_pct": round(100 * done / due)}
        m["misses"] = [k for k, t in TARGETS.items() if (m[k] < t if k == "roadmap_pct" else m[k] > t)]
        out.append(m)
    return out


def oncall() -> dict:
    total = sum(ONCALL.values())
    fair = total / len(ONCALL)
    return {"shifts": ONCALL, "overloaded": [k for k, v in ONCALL.items() if v > fair * 1.3]}


def mvp(capacity_weeks: int) -> list[dict]:
    """Greedy by value per week among items whose dependencies are already in."""
    chosen, left, spent = [], list(BACKLOG), 0
    while True:
        ready = [b for b in left if set(b[3]) <= set(chosen) and spent + b[2] <= capacity_weeks]
        if not ready:
            break
        best = max(ready, key=lambda b: b[1] / b[2])
        chosen.append(best[0])
        spent += best[2]
        left.remove(best)
    order = {name: i + 1 for i, name in enumerate(chosen)}
    return [{"item": b[0], "value": b[1], "weeks": b[2], "order": order.get(b[0])} for b in
            sorted(BACKLOG, key=lambda b: order.get(b[0], 99))]
