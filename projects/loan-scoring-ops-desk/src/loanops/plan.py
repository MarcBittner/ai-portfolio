"""Quarter planning for a five-engineer ML platform team. Capacity and estimates are in engineer-weeks."""

WEEKS = 13
# (name, level, on-call weeks, leave weeks)
TEAM = [("Engineer 1", "Senior", 3, 1), ("Engineer 2", "Senior", 3, 2), ("Engineer 3", "Mid", 3, 1),
        ("Engineer 4", "Mid", 2, 1), ("Engineer 5", "Mid, new hire", 2, 0)]
ONCALL_COST = 0.6
NEW_HIRE_RAMP = 4

# (id, title, kind, weeks, priority)
WORK = [
    ("ot-feature", "Streaming feature pipeline for the new partner", "Roadmap", 14, 2),
    ("self-serve", "Self-serve model deployment for data scientists", "Roadmap", 12, 3),
    ("batch", "Move batch training jobs to scheduled pipelines", "Roadmap", 8, 5),
    ("tickets", "Data science support requests", "Run the business", 9, 1),
    ("upgrades", "Cluster and library upgrades", "Run the business", 6, 4),
    ("monitor", "Model drift monitoring for every live model", "Operational excellence", 7, 4),
    ("debt", "Retire the old scoring service", "Operational excellence", 6, 6),
]
FOLLOW_UPS = {
    "stream_lag": ("fu-lag", "Alert on feature age and hold decisions when it is stale", "Incident follow-up", 4, 0),
    "partner_launch": ("fu-load", "Autoscaling and load test before each partner launch", "Incident follow-up", 5, 0),
    "big_model": ("fu-model", "Block releases that miss the latency budget", "Incident follow-up", 3, 0),
}


def capacity():
    people = []
    for name, level, oncall, leave in TEAM:
        ramp = NEW_HIRE_RAMP if "new" in level else 0
        people.append({"name": name, "level": level, "oncall_weeks": oncall, "leave_weeks": leave,
                       "weeks": round(WEEKS - leave - ramp - oncall * ONCALL_COST, 1)})
    return people


def quarter(incidents=()):
    people = capacity()
    total = round(sum(p["weeks"] for p in people), 1)
    items = [FOLLOW_UPS[i] for i in dict.fromkeys(incidents) if i in FOLLOW_UPS] + WORK
    used, out = 0.0, []
    for key, title, kind, weeks, priority in sorted(items, key=lambda w: w[4]):
        fits = used + weeks <= total
        used += weeks if fits else 0
        out.append({"id": key, "title": title, "kind": kind, "weeks": weeks, "committed": fits})
    mix = {}
    for w in out:
        if w["committed"]:
            mix[w["kind"]] = mix.get(w["kind"], 0) + w["weeks"]
    return {"people": people, "capacity": total, "committed": used, "items": out, "mix": mix}
