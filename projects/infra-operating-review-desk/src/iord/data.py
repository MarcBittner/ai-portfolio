"""A made-up quarter for a made-up fleet-telemetry platform. Nothing here is real."""

CLASSES = {
    "capacity": "ran out of a resource or hit a limit",
    "isolation": "one failure spread across cells, regions or tenants",
    "rollout": "a change went out too wide or too fast",
    "detection": "monitoring missed it or paged late",
    "recovery": "failover, restore or backup did not work",
    "toil": "a manual, repeated operational task",
}

TEAM_WEEKS = 30

DOMAINS = {
    "compute": {"owner": "Priya", "backup": "Marek", "region_tz": "UTC+5:30"},
    "networking": {"owner": "Marek", "backup": "Priya", "region_tz": "UTC+1"},
    "storage": {"owner": "Dana", "backup": None, "region_tz": "UTC-8"},
    "control plane": {"owner": None, "backup": None, "region_tz": "UTC-5"},
}

INCIDENTS = [
    {"id": "I1", "domain": "storage", "minutes": 94, "truth": "capacity",
     "text": "The telemetry ingest database in eu-central filled its volume. Writes stalled until we grew the disk by hand."},
    {"id": "I2", "domain": "control plane", "minutes": 71, "truth": "isolation",
     "text": "A bad tenant config crashed the shared scheduler and every cell in all three regions lost scheduling at once."},
    {"id": "I3", "domain": "compute", "minutes": 38, "truth": "rollout",
     "text": "A new node image was pushed to the whole fleet in one step. Pods crash looped until the image was rolled back."},
    {"id": "I4", "domain": "networking", "minutes": 52, "truth": "detection",
     "text": "A transit link dropped packets for most of an hour before a customer told us. No alert covered that path."},
    {"id": "I5", "domain": "storage", "minutes": 130, "truth": "recovery",
     "text": "Restoring the device metadata store from backup failed twice because the restore script assumed the old schema."},
    {"id": "I6", "domain": "compute", "minutes": 25, "truth": "toil",
     "text": "An engineer was woken to manually restart the same stuck video transcoding workers, the fourth time this month."},
    {"id": "I7", "domain": "control plane", "minutes": 45, "truth": "rollout",
     "text": "A Terraform apply changed security rules in every region together and cut service to service traffic."},
    {"id": "I8", "domain": "storage", "minutes": 20, "truth": None,
     "text": "Dashboards looked odd for a while and then they were fine. Nobody knows what happened."},
]

CAPACITY = [
    {"id": "C1", "domain": "storage", "resource": "ingest DB volume, eu-central", "used": 82, "limit": 100,
     "weekly_growth": 2.6, "lead_weeks": 6},
    {"id": "C2", "domain": "compute", "resource": "Kubernetes pod IPs, us-west", "used": 61, "limit": 100,
     "weekly_growth": 1.1, "lead_weeks": 3},
    {"id": "C3", "domain": "networking", "resource": "NAT gateway ports, us-east", "used": 70, "limit": 100,
     "weekly_growth": 0.6, "lead_weeks": 2},
]

DR = [
    {"id": "D1", "domain": "storage", "service": "device metadata store", "rto_target_min": 60, "last_drill_min": 130},
    {"id": "D2", "domain": "control plane", "service": "scheduler and config", "rto_target_min": 30, "last_drill_min": None},
]

COST = [
    {"id": "S1", "domain": "compute", "what": "idle on-demand nodes (28% average use)", "monthly_usd": 41000},
    {"id": "S2", "domain": "storage", "what": "raw video kept in the hot tier past 30 days", "monthly_usd": 23000},
]

# Pages in the last 30 days: (engineer, home timezone, pages, pages between 22:00 and 07:00 local)
ONCALL = [
    ("Priya", "UTC+5:30", 31, 14),
    ("Marek", "UTC+1", 12, 3),
    ("Dana", "UTC-8", 29, 11),
    ("Sam", "UTC-5", 9, 2),
]

# needs: incident classes that justify the work; refs: capacity, DR and cost rows it addresses
INITIATIVES = [
    {"id": "R1", "title": "Capacity forecasting with auto-grow on ingest storage", "domain": "storage",
     "weeks": 5, "needs": ["capacity"], "refs": ["C1"]},
    {"id": "R2", "title": "Cell-isolated control plane: one scheduler per cell", "domain": "control plane",
     "weeks": 14, "needs": ["isolation"], "refs": ["D2"]},
    {"id": "R3", "title": "Staged rollouts for images and Terraform: canary cell, bake, then region", "domain": "compute",
     "weeks": 8, "needs": ["rollout"], "refs": []},
    {"id": "R4", "title": "Tested restores: schema-aware scripts and a monthly drill", "domain": "storage",
     "weeks": 6, "needs": ["recovery"], "refs": ["D1", "D2"]},
    {"id": "R5", "title": "Path monitoring on transit links", "domain": "networking",
     "weeks": 3, "needs": ["detection"], "refs": []},
    {"id": "R6", "title": "Self-healing for stuck workers", "domain": "compute",
     "weeks": 3, "needs": ["toil"], "refs": []},
    {"id": "R7", "title": "Rightsize compute and tier old video", "domain": "compute",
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
