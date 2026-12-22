"""Invented sample platform. No real system, person or patient."""

SERVICES = [
    {"id": "screening-intake", "name": "Member screening intake", "runs_on": "AWS ECS Fargate", "target": 99.9, "bad_30d": 29.0, "bad_1h": 0.0,
     "change": "New depression screening questionnaire", "fix": False},
    {"id": "crisis-escalation", "name": "Crisis escalation alerts", "runs_on": "AWS Lambda and SQS", "target": 99.95, "bad_30d": 24.0, "bad_1h": 0.0,
     "change": "Re-order alert routing rules", "fix": False},
    {"id": "care-team-worklist", "name": "Care team worklist", "runs_on": "Azure App Service", "target": 99.5, "bad_30d": 41.0, "bad_1h": 0.0,
     "change": "New caseload filters", "fix": False},
    {"id": "claims-feed", "name": "Claims feed to SQL Server", "runs_on": "Data center, Windows VM and IIS", "target": 99.0, "bad_30d": 395.0, "bad_1h": 0.0,
     "change": "Index change on the care plan table", "fix": True},
]

INCIDENTS = [
    {"id": "INC-214", "service": "claims-feed", "day": "Nov 28", "cause": "SQL Server blocking on care plan writes", "minutes": 110, "fix": "Killed the blocking session"},
    {"id": "INC-221", "service": "claims-feed", "day": "Dec 6", "cause": "SQL Server blocking on care plan writes", "minutes": 95, "fix": "Restarted the import job"},
    {"id": "INC-230", "service": "claims-feed", "day": "Dec 17", "cause": "SQL Server blocking on care plan writes", "minutes": 130, "fix": "Killed the blocking session"},
    {"id": "INC-226", "service": "care-team-worklist", "day": "Dec 12", "cause": "Expired API certificate", "minutes": 41, "fix": "Renewed by hand"},
    {"id": "INC-228", "service": "crisis-escalation", "day": "Dec 15", "cause": "Alert queue backlog after a deploy", "minutes": 14, "fix": "Rolled back the deploy"},
]

TOIL = [
    {"id": "app-pool", "task": "Restart the stuck IIS app pool on the claims server", "minutes": 25, "per_month": 22, "script": "scripts/Restart-StuckAppPool.ps1"},
    {"id": "access", "task": "Grant and remove temporary database access", "minutes": 20, "per_month": 30, "script": None},
    {"id": "certs", "task": "Check and renew expiring certificates", "minutes": 45, "per_month": 4, "script": None},
    {"id": "evidence", "task": "Collect change evidence for the compliance audit", "minutes": 180, "per_month": 3, "script": None},
]
