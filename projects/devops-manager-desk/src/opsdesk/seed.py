"""Invented data. Days are offsets from today, so overdue items stay overdue."""
import random

ENGINEERS = [
    {"id": "sam", "name": "Sam Okafor", "level": "Senior DevOps Engineer"},
    {"id": "priya", "name": "Priya Raman", "level": "DevOps Engineer II"},
    {"id": "luis", "name": "Luis Moreno", "level": "DevOps Engineer II"},
    {"id": "mei", "name": "Mei Tanaka", "level": "Senior DevOps Engineer"},
    {"id": "jordan", "name": "Jordan Ellis", "level": "DevOps Engineer I"},
]

# name, owner, deploys per week, median lead hours, failure share, restore minutes, monthly AWS dollars (now, before)
SERVICES = [
    ("document-sync", "mei", 9, 6, 0.07, 28, 8400, 9100),
    ("markup-api", "priya", 6, 14, 0.12, 46, 6100, 5900),
    ("session-gateway", "sam", 3, 30, 0.22, 95, 11800, 9400),
    ("licensing", "luis", 2, 52, 0.10, 61, 2300, 2350),
    ("search-indexer", "jordan", 4, 22, 0.15, 120, 4700, 4200),
]

INCIDENTS = [
    {"id": "INC-214", "service": "session-gateway", "days_ago": 20, "lead": "sam", "minutes": 95,
     "title": "Live sessions dropped during node upgrade"},
    {"id": "INC-219", "service": "search-indexer", "days_ago": 12, "lead": "sam", "minutes": 140,
     "title": "Indexer queue backed up for two hours"},
    {"id": "INC-223", "service": "session-gateway", "days_ago": 6, "lead": "mei", "minutes": 52,
     "title": "Database connections exhausted after release"},
]

ACTIONS = [
    {"id": 1, "incident": "INC-214", "title": "Add a PodDisruptionBudget to session-gateway", "owner": "sam",
     "due_in": -8, "done": False},
    {"id": 2, "incident": "INC-219", "title": "Alert on indexer queue age", "owner": None, "due_in": -2,
     "done": False},
    {"id": 3, "incident": "INC-223", "title": "Set a connection pool limit and load test it", "owner": "mei",
     "due_in": 6, "done": False},
    {"id": 4, "incident": "INC-219", "title": "Write the indexer restart runbook", "owner": "jordan", "due_in": -1,
     "done": True},
]

# engineer, days ago, hour of day, service, whether a person had to do something
_PAGES = [
    ("sam", 2, 2, "session-gateway", True), ("sam", 3, 23, "session-gateway", False),
    ("sam", 6, 3, "session-gateway", True), ("sam", 9, 1, "search-indexer", False),
    ("sam", 12, 4, "search-indexer", True), ("sam", 13, 0, "search-indexer", False),
    ("sam", 20, 2, "session-gateway", True), ("mei", 16, 23, "document-sync", True),
    ("priya", 24, 5, "markup-api", False), ("priya", 17, 14, "markup-api", True),
    ("luis", 26, 11, "licensing", True), ("mei", 6, 15, "session-gateway", True),
    ("jordan", 11, 10, "search-indexer", False),
]

ROTATION = ["sam", "priya", "sam", "luis"]

GOALS = [
    {"id": 1, "engineer": "sam", "title": "Hand session-gateway on-call knowledge to a second owner",
     "progress": 25},
    {"id": 2, "engineer": "priya", "title": "Lead an incident as commander", "progress": 40},
    {"id": 3, "engineer": "luis", "title": "Move licensing to the shared Terraform modules", "progress": 60},
    {"id": 4, "engineer": "mei", "title": "Mentor one engineer through a production readiness review",
     "progress": 50},
    {"id": 5, "engineer": "jordan", "title": "AWS Solutions Architect Associate study plan", "progress": 30},
]


def deploys() -> dict[str, list[dict]]:
    rng = random.Random(7)
    out = {}
    for name, _, per_week, lead, fail, restore, *_ in SERVICES:
        total = per_week * 4
        failed = set(rng.sample(range(total), round(total * fail)))
        out[name] = [{"days_ago": i * 28 // total,
                      "lead_hours": round(lead * rng.uniform(0.7, 1.3), 1),
                      "restore_minutes": round(restore * rng.uniform(0.8, 1.2)) if i in failed else None}
                     for i in range(total)]
    return out


def pages() -> list[dict]:
    return [{"engineer": e, "days_ago": d, "hour": h, "service": s, "actionable": a} for e, d, h, s, a in _PAGES]


def manifest(service: str) -> str:
    good = service in ("document-sync", "markup-api")
    probes = """
          readinessProbe:
            httpGet: {path: /ready, port: 8080}
          livenessProbe:
            httpGet: {path: /health, port: 8080}""" if good else ""
    budget = f"""
---
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: {service}
spec:
  minAvailable: 1
  selector:
    matchLabels: {{app: {service}}}""" if good else ""
    return f"""apiVersion: apps/v1
kind: Deployment
metadata:
  name: {service}
spec:
  replicas: {3 if good else 1}
  selector:
    matchLabels: {{app: {service}}}
  template:
    metadata:
      labels: {{app: {service}}}
    spec:
      securityContext:
        runAsNonRoot: true
      containers:
        - name: app
          image: registry.example.internal/{service}:{"1.42.0" if good else "latest"}{probes}
          resources:
            requests: {{cpu: 250m, memory: 256Mi}}
            limits: {{memory: 512Mi}}
          env:
            - name: DB_PASSWORD
{'''              valueFrom:
                secretKeyRef: {name: db, key: password}''' if good else '              value: "change-me"'}{budget}
"""


def terraform(service: str) -> str:
    good = service in ("document-sync", "markup-api")
    flag = "true" if good else "false"
    action = '["s3:GetObject", "s3:PutObject"]' if good else '["s3:*"]'
    alarm = f"""
resource "aws_cloudwatch_metric_alarm" "errors" {{
  alarm_name          = "{service}-5xx"
  comparison_operator = "GreaterThanThreshold"
  evaluation_periods  = 3
  metric_name         = "HTTPCode_Target_5XX_Count"
  namespace           = "AWS/ApplicationELB"
  period              = 60
  statistic           = "Sum"
  threshold           = 10
}}
""" if good else ""
    return f"""resource "aws_db_instance" "main" {{
  identifier              = "{service}"
  engine                  = "postgres"
  instance_class          = "db.r6g.large"
  multi_az                = {flag}
  storage_encrypted       = true
  deletion_protection     = {flag}
  backup_retention_period = {7 if good else 0}
}}

resource "aws_iam_role_policy" "app" {{
  role   = "{service}"
  policy = jsonencode({{
    Version   = "2012-10-17"
    Statement = [{{ Effect = "Allow", Action = {action}, Resource = "arn:aws:s3:::{service}/*" }}]
  }})
}}
{alarm}"""
