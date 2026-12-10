"""A made-up quarter for a made-up virtual-care platform. Nothing here is real."""

CLASSES = {
    "capacity": "ran out of a resource or hit a limit",
    "isolation": "one failure spread across cells, regions or tenants",
    "rollout": "a change went out too wide or too fast",
    "detection": "monitoring missed it or paged late",
    "recovery": "failover, restore or backup did not work",
    "toil": "a manual, repeated operational task",
}

TEAM_WEEKS = 30
SLO_WINDOW_DAYS = 90

DOMAINS = {
    "compute": {"owner": "Priya", "backup": "Marek", "monthly_usd": 188000, "budget_usd": 160000},
    "networking": {"owner": "Marek", "backup": "Priya", "monthly_usd": 54000, "budget_usd": 60000},
    "storage": {"owner": "Dana", "backup": None, "monthly_usd": 121000, "budget_usd": 105000},
    "delivery tooling": {"owner": None, "backup": None, "monthly_usd": 22000, "budget_usd": 25000},
}

# other_bad_min: unavailable minutes in the window that no incident was opened for
SLOS = [
    {"id": "L1", "domain": "storage", "service": "member records API", "target": 99.9, "other_bad_min": 18},
    {"id": "L2", "domain": "networking", "service": "video visit join", "target": 99.9, "other_bad_min": 21},
    {"id": "L3", "domain": "compute", "service": "appointment booking", "target": 99.9, "other_bad_min": 12},
    {"id": "L4", "domain": "delivery tooling", "service": "deploy pipeline", "target": 99.5, "other_bad_min": 140},
]

INCIDENTS = [
    {"id": "I1", "domain": "storage", "slo": "L1", "minutes": 74, "truth": "capacity",
     "text": "The member records database filled its volume. Charts would not save until we grew the disk by hand."},
    {"id": "I2", "domain": "networking", "slo": "L2", "minutes": 61, "truth": "isolation",
     "text": "One employer's bulk eligibility sync overloaded the shared proxy and video visits failed for every other tenant."},
    {"id": "I3", "domain": "compute", "slo": "L3", "minutes": 38, "truth": "rollout",
     "text": "A new node image was pushed to the whole fleet in one step. Booking pods crash looped until the image was rolled back."},
    {"id": "I4", "domain": "networking", "slo": "L2", "minutes": 52, "truth": "detection",
     "text": "Video visits could not connect from one carrier for most of an hour before a provider told us. No alert covered that path."},
    {"id": "I5", "domain": "storage", "slo": "L1", "minutes": 66, "truth": "recovery",
     "text": "Restoring the intake forms store from backup failed twice because the restore script assumed the old schema."},
    {"id": "I6", "domain": "compute", "slo": "L3", "minutes": 25, "truth": "toil",
     "text": "An engineer was woken to manually restart the same stuck appointment reminder workers, the fourth time this month."},
    {"id": "I7", "domain": "delivery tooling", "slo": "L4", "minutes": 45, "truth": "rollout",
     "text": "A Terraform apply changed firewall rules in every region together and cut service to service traffic."},
    {"id": "I8", "domain": "storage", "slo": "L1", "minutes": 8, "truth": None,
     "text": "Dashboards looked odd for a while and then they were fine. Nobody knows what happened."},
]

CAPACITY = [
    {"id": "C1", "domain": "storage", "resource": "member records DB volume", "used": 82, "limit": 100,
     "weekly_growth": 2.6, "lead_weeks": 6},
    {"id": "C2", "domain": "compute", "resource": "Kubernetes pod IPs, us-east", "used": 61, "limit": 100,
     "weekly_growth": 1.1, "lead_weeks": 3},
    {"id": "C3", "domain": "networking", "resource": "video relay bandwidth at Monday peak", "used": 70, "limit": 100,
     "weekly_growth": 0.6, "lead_weeks": 2},
]

DR = [
    {"id": "D1", "domain": "storage", "service": "member records database", "rto_target_min": 60, "last_drill_min": 130},
    {"id": "D2", "domain": "delivery tooling", "service": "Terraform state and deploy pipeline", "rto_target_min": 30,
     "last_drill_min": None},
]

COST = [
    {"id": "S1", "domain": "compute", "what": "idle on-demand nodes (28% average use)", "monthly_usd": 31000},
    {"id": "S2", "domain": "storage", "what": "visit recordings kept in the hot tier past 30 days", "monthly_usd": 19000},
]

# Pages in the last 30 days: (engineer, home timezone, pages, pages between 22:00 and 07:00 local)
ONCALL = [
    ("Priya", "UTC-5", 31, 14),
    ("Marek", "UTC-5", 12, 3),
    ("Dana", "UTC-8", 29, 11),
    ("Sam", "UTC-8", 9, 2),
]

# needs: incident classes that justify the work; refs: capacity, DR and cost rows it addresses
INITIATIVES = [
    {"id": "R1", "title": "Capacity forecasting with auto-grow on the records database", "domain": "storage",
     "weeks": 5, "needs": ["capacity"], "refs": ["C1", "L1"]},
    {"id": "R2", "title": "Per-tenant rate limits and a separate proxy pool for video visits", "domain": "networking",
     "weeks": 9, "needs": ["isolation"], "refs": ["L2"]},
    {"id": "R3", "title": "Staged rollouts for images and Terraform: canary, bake, then region", "domain": "delivery tooling",
     "weeks": 8, "needs": ["rollout"], "refs": ["L4"]},
    {"id": "R4", "title": "Tested restores: schema-aware scripts and a monthly drill", "domain": "storage",
     "weeks": 6, "needs": ["recovery"], "refs": ["D1", "D2"]},
    {"id": "R5", "title": "Synthetic video joins from each carrier, alerting on SLO burn rate", "domain": "networking",
     "weeks": 3, "needs": ["detection"], "refs": ["L2"]},
    {"id": "R6", "title": "Self-healing for stuck reminder workers", "domain": "compute",
     "weeks": 3, "needs": ["toil"], "refs": []},
    {"id": "R7", "title": "Rightsize compute and move old recordings to a cold tier", "domain": "compute",
     "weeks": 4, "needs": [], "refs": ["S1", "S2"]},
]

# Labelled writeups for the offline regression gate, separate from the quarter above.
HOLDOUT = [
    ("The queue broker hit its connection limit and refused new clients.", "capacity"),
    ("The log volume ran out of space and the agents stopped.", "capacity"),
    ("We exhausted subnet IP addresses and new pods could not start.", "capacity"),
    ("One noisy tenant saturated the shared proxy and slowed every other tenant.", "isolation"),
    ("A single DNS zone failure took down all regions at once.", "isolation"),
    ("A feature flag was enabled for the whole fleet in one step and had to be rolled back.", "rollout"),
    ("The deploy went to all regions together and broke the API.", "rollout"),
    ("The certificate monitor was muted, so no alert fired and a customer reported it.", "detection"),
    ("Error rates climbed for two hours before anyone noticed; the dashboard had no alarm.", "detection"),
    ("Failover to the standby did not work because replication had been off for a week.", "recovery"),
    ("The backup could not be restored; the snapshot was incomplete.", "recovery"),
    ("Someone had to manually rotate the same credentials again by hand.", "toil"),
    ("On-call restarted the stuck cron job by hand for the third time.", "toil"),
    ("Something was slow for a bit and recovered on its own.", None),
]
