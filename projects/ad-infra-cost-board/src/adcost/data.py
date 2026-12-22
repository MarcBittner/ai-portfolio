"""Invented spend, usage and vendor records for one ad serving platform, June to November."""
import math

MONTHS = ["2026-06", "2026-07", "2026-08", "2026-09", "2026-10", "2026-11"]
GROWTH = [0.90, 0.92, 0.95, 0.96, 0.98, 1.00]

SERVICES = {
    # service: (team, million ad decisions in June, in November)
    "bid-gateway": ("Bidding", 34000, 41000),
    "ad-decision-server": ("Decisioning", 34500, 38000),
    "audience-segmenter": ("Audience Data", 33000, 36000),
    "frequency-capper": ("Decisioning", 37800, 38000),
    "reporting-pipeline": ("Measurement", 37000, 41000),
}

# id, resource, vendor, category, service, env, November dollars, tagged
_ROWS = [
    ("r01", "bid-gateway fleet (c7g)", "AWS", "compute", "bid-gateway", "prod", 112000, True),
    ("r02", "bid-gateway load balancers", "AWS", "network", "bid-gateway", "prod", 21000, True),
    ("r03", "decision server fleet (c7i)", "AWS", "compute", "ad-decision-server", "prod", 96000, True),
    ("r04", "decision cache (ElastiCache)", "AWS", "database", "ad-decision-server", "prod", 34000, True),
    ("r05", "segment store (DynamoDB)", "AWS", "database", "audience-segmenter", "prod", 47000, True),
    ("r06", "segment build jobs (all-purpose clusters)", "Databricks", "data platform", "audience-segmenter", "prod", 58000, True),
    ("r07", "segment staging fleet, left running overnight", "AWS", "compute", "audience-segmenter", "staging", 19000, True),
    ("r08", "capper fleet (m4)", "AWS", "compute", "frequency-capper", "prod", 27000, True),
    ("r09", "capper volumes (gp2)", "AWS", "storage", "frequency-capper", "prod", 11000, True),
    ("r10", "impression warehouse", "Snowflake", "data platform", "reporting-pipeline", "prod", 63000, True),
    ("r11", "report export buckets", "AWS", "storage", "reporting-pipeline", "prod", 18000, True),
    ("r12", "metrics and traces, all services", "Datadog", "observability", None, "prod", 44000, False),
    ("r13", "second log search cluster", "AWS", "observability", None, "prod", 23000, False),
    ("r14", "cross-zone data transfer", "AWS", "network", None, "prod", 29000, False),
    ("r15", "unnamed r7g instances", "AWS", "compute", None, "prod", 16000, False),
]


def line_items():
    out = []
    for i, (rid, name, vendor, category, service, env, nov, tagged) in enumerate(_ROWS):
        monthly = [round(nov * g * (1 + 0.015 * math.sin(i + m))) for m, g in enumerate(GROWTH[:-1])] + [nov]
        out.append({"id": rid, "resource": name, "vendor": vendor, "category": category, "service": service,
                    "team": SERVICES[service][0] if service else None, "env": env, "tagged": tagged, "monthly": monthly})
    return out


def hourly_usage():
    """720 hours of on-demand-priced compute dollars: a daily ad traffic curve with busier weekends."""
    out = []
    for h in range(720):
        day, hour = divmod(h, 24)
        daily = 1 + 0.38 * math.sin((hour - 14) / 24 * 2 * math.pi)
        weekend = 1.12 if day % 7 in (5, 6) else 1.0
        out.append(372 * daily * weekend * (1 + 0.03 * math.sin(h * 0.71)))
    return out


# id, title, resource, how it was found, fix, estimated monthly saving, monthly run rate read after the change
FINDINGS = [
    ("f1", "Move segment builds to job clusters", "r06", "Scheduled jobs running on all-purpose clusters, billed at the higher rate.",
     "Run each scheduled build on a job cluster that stops when it ends.", 21000, 36500),
    ("f2", "Stop the staging fleet out of hours", "r07", "Staging fleet at under 4% CPU from 8 pm to 7 am and all weekend.",
     "Scale to zero on a schedule.", 11000, 8400),
    ("f3", "Retire the second log search cluster", "r13", "Same logs already indexed by the shared observability platform.",
     "Point the last two dashboards at the shared platform, then delete the cluster.", 23000, 0),
    ("f4", "Cut unused custom metrics", "r12", "61% of custom metrics were not read by any monitor or dashboard in 30 days.",
     "Drop the unread tags at the agent.", 13000, 40100),
    ("f5", "Move capper volumes from gp2 to gp3", "r09", "gp2 volumes sized for throughput, not space.",
     "Change the volume type in Terraform and set throughput explicitly.", 2200, 8800),
    ("f6", "Keep cache traffic inside the zone", "r14", "Decision servers read cache replicas in other zones.",
     "Turn on zone-aware reads in the cache client.", 12000, 18500),
]

VENDORS = [
    {"vendor": "AWS", "commit": 6200000, "used": 4470000, "months_left": 5, "availability": "99.98%", "incidents": 1,
     "asks": ["Zone-aware routing for the load balancers", "Capacity reservation for c7g ahead of the holiday peak"],
     "contract": "Commitment renews in May. Size the renewal after the savings below land, not before."},
    {"vendor": "Databricks", "commit": 720000, "used": 511000, "months_left": 4, "availability": "99.9%", "incidents": 2,
     "asks": ["Faster job cluster start so builds can leave all-purpose clusters", "Per-job cost in the billing export"],
     "contract": "Ask for job-compute rate protection for the second year."},
    {"vendor": "Snowflake", "commit": 780000, "used": 668000, "months_left": 4, "availability": "99.95%", "incidents": 0,
     "asks": ["Warehouse-level budgets with alerts", "Clearer clustering cost reporting"],
     "contract": "On track to run out early. Negotiate the top-up rate now."},
    {"vendor": "Datadog", "commit": 540000, "used": 372000, "months_left": 4, "availability": "99.9%", "incidents": 1,
     "asks": ["Usage report by team tag", "A cap on custom metric overage"],
     "contract": "Renewal is the time to move the retired log volume into one committed tier."},
]
