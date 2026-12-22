"""Invented estate: three homecare platforms brought together by acquisition, colocated and AWS."""

PRACTICES = {"slo": "SLO agreed", "alerts": "Burn-rate alerts", "runbook": "Runbook",
             "oncall": "Shared on-call", "pipeline": "Deploys by pipeline"}

# bad_minutes: minutes of the last 30 days that missed the service level
SERVICES = [
    {"id": "evv", "name": "Visit clock-in (EVV)", "platform": "Core platform", "hosting": "AWS us-east-1",
     "slo": 99.9, "bad_minutes": 19, "practices": ["slo", "alerts", "runbook", "oncall", "pipeline"]},
    {"id": "claims", "name": "Claims submission to payers", "platform": "Core platform", "hosting": "AWS us-east-1",
     "slo": 99.9, "bad_minutes": 31, "practices": ["slo", "alerts", "runbook", "oncall", "pipeline"]},
    {"id": "state-feed", "name": "State aggregator visit feed", "platform": "Acquired billing platform",
     "hosting": "Colocation, New Jersey", "slo": 99.5, "bad_minutes": 262,
     "practices": ["slo", "runbook"]},
    {"id": "scheduling", "name": "Caregiver scheduling", "platform": "Acquired agency platform",
     "hosting": "Colocation, Texas", "slo": 99.5, "bad_minutes": 140, "practices": ["runbook", "oncall"]},
    {"id": "mobile-api", "name": "Caregiver mobile app API", "platform": "Core platform", "hosting": "AWS us-east-2",
     "slo": 99.9, "bad_minutes": 12, "practices": ["slo", "alerts", "runbook", "oncall", "pipeline"]},
]

CHANGES = [
    {"id": "CHG-214", "service": "state-feed", "title": "Move the state feed database to new colocation storage",
     "touches_data": True, "business_hours": True, "rollback": "", "status": "waiting"},
    {"id": "CHG-215", "service": "evv", "title": "Add a second GPS check to visit clock-in",
     "touches_data": False, "business_hours": False,
     "rollback": "Turn the gps_second_check flag off", "status": "waiting"},
    {"id": "CHG-216", "service": "claims", "title": "Change the claim batch size sent to payers",
     "touches_data": True, "business_hours": False,
     "rollback": "Restore batch size 500 and resend the held batch", "status": "waiting"},
    {"id": "CHG-213", "service": "scheduling", "title": "Patch the scheduling web servers",
     "touches_data": False, "business_hours": True,
     "rollback": "Restore the previous server image", "status": "done"},
]

INCIDENTS = [
    {"id": "INC-88", "service": "scheduling", "change": "CHG-213", "severity": "SEV2", "started": "Today 09:14",
     "impact": "Some agencies cannot open the week schedule",
     "next_step": "Restore the previous server image on the two patched web servers"},
]

# monthly US dollars
SPEND = [
    {"platform": "Core platform", "budget": 182000, "forecast": 176400},
    {"platform": "Acquired billing platform", "budget": 64000, "forecast": 71800},
    {"platform": "Acquired agency platform", "budget": 41000, "forecast": 47300},
]

SAVINGS = [
    {"id": "idle-db", "platform": "Acquired billing platform", "item": "Two reporting database copies with no reads in 30 days",
     "monthly": 4200},
    {"id": "nonprod", "platform": "Core platform", "item": "Test environments running nights and weekends",
     "monthly": 6900},
    {"id": "dup-monitoring", "platform": "Acquired agency platform",
     "item": "A second paid monitoring tool doing the same job as the shared one", "monthly": 3800},
    {"id": "snapshots", "platform": "Acquired agency platform", "item": "Disk snapshots older than the retention rule",
     "monthly": 2900},
]
