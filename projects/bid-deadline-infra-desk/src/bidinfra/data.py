"""Invented platform. Times are minutes after midnight, US Eastern."""

COMPONENTS = {
    "network": {"name": "AWS network (VPC, routes, security groups)", "needs": []},
    "secrets": {"name": "Secrets Manager", "needs": []},
    "certs": {"name": "Market submission certificates", "needs": ["secrets"]},
    "eks": {"name": "EKS cluster", "needs": ["network"]},
    "rds": {"name": "RDS (orchestrator metadata)", "needs": ["network"]},
    "snowflake": {"name": "Snowflake warehouse", "needs": []},
    "dagster": {"name": "Dagster control plane", "needs": ["eks", "rds", "secrets"]},
    "github": {"name": "GitHub (deploys and fixes)", "needs": []},
    "vpn": {"name": "Remote access VPN", "needs": ["network"]},
}

# ready: when the input data lands. minutes: how long one clean run takes.
BIDS = [
    {"id": "east", "name": "East day-ahead bids", "ready": 450, "deadline": 660, "minutes": 95,
     "needs": ["dagster", "snowflake", "certs"]},
    {"id": "texas", "name": "Texas day-ahead bids", "ready": 420, "deadline": 660, "minutes": 110,
     "needs": ["dagster", "snowflake", "certs"]},
    {"id": "west", "name": "West day-ahead bids", "ready": 630, "deadline": 780, "minutes": 70,
     "needs": ["dagster", "snowflake", "certs"]},
    {"id": "virtual", "name": "Virtual bids", "ready": 540, "deadline": 660, "minutes": 40,
     "needs": ["dagster", "snowflake"]},
    {"id": "realtime", "name": "Real-time offer update", "ready": 960, "deadline": 1080, "minutes": 45,
     "needs": ["eks", "snowflake", "certs"]},
]

# Minutes a component is unusable while each kind of change is applied.
CHANGES = {
    "eks-upgrade": {"name": "EKS version upgrade", "component": "eks", "minutes": 90},
    "node-rotation": {"name": "Node group replacement", "component": "eks", "minutes": 40},
    "rds-patch": {"name": "RDS engine patch", "component": "rds", "minutes": 30},
    "warehouse-resize": {"name": "Snowflake warehouse resize", "component": "snowflake", "minutes": 10},
    "secret-rotation": {"name": "Secrets rotation", "component": "secrets", "minutes": 20},
    "cert-renewal": {"name": "Market certificate renewal", "component": "certs", "minutes": 60},
    "network-change": {"name": "Route and security group change", "component": "network", "minutes": 30},
}

# Terraform resource type prefix -> (component, minutes if updated in place, minutes if replaced)
RESOURCE_TYPES = [
    ("aws_eks_node_group", "eks", 20, 40),
    ("aws_eks_addon", "eks", 10, 20),
    ("aws_eks_cluster", "eks", 90, 240),
    ("aws_db_instance", "rds", 30, 180),
    ("aws_rds_", "rds", 30, 180),
    ("aws_secretsmanager_", "secrets", 5, 30),
    ("aws_acm_certificate", "certs", 10, 60),
    ("aws_vpc", "network", 15, 240),
    ("aws_subnet", "network", 15, 120),
    ("aws_route", "network", 10, 30),
    ("aws_security_group", "network", 10, 30),
    ("aws_vpn_", "vpn", 10, 60),
    ("aws_ec2_client_vpn", "vpn", 10, 60),
    ("snowflake_warehouse", "snowflake", 10, 30),
]
HELM_RELEASES = {"dagster": ("dagster", 25, 60)}

SAMPLE_PLAN = {
    "resource_changes": [
        {"address": "aws_eks_node_group.pipelines", "type": "aws_eks_node_group",
         "change": {"actions": ["delete", "create"]}},
        {"address": "snowflake_warehouse.bidding", "type": "snowflake_warehouse", "change": {"actions": ["update"]}},
        {"address": "aws_security_group.dagster_db", "type": "aws_security_group", "change": {"actions": ["update"]}},
        {"address": "aws_s3_bucket.reports", "type": "aws_s3_bucket", "change": {"actions": ["no-op"]}},
    ]
}

# per_year: how often the failure is expected. before/after: minutes of outage each time, today and once done.
BACKLOG = [
    {"id": "certs", "name": "Automate market certificate renewal and alert 30 days ahead", "weeks": 2,
     "component": "certs", "per_year": 1.0, "before": 240, "after": 15,
     "tradeoff": "Some certificates are issued by outside parties, so renewal stays partly manual."},
    {"id": "snowflake", "name": "Separate Snowflake warehouses per team for bidding", "weeks": 3,
     "component": "snowflake", "per_year": 6.0, "before": 45, "after": 10,
     "tradeoff": "More warehouses cost more when idle and need their own sizing."},
    {"id": "eks", "name": "Set an EKS upgrade cadence with a spare node group", "weeks": 4,
     "component": "eks", "per_year": 3.0, "before": 90, "after": 15,
     "tradeoff": "A spare node group is extra capacity that sits unused most days."},
    {"id": "dagster", "name": "Rebuild the Dagster control plane from code in under 20 minutes", "weeks": 3,
     "component": "dagster", "per_year": 2.0, "before": 180, "after": 20,
     "tradeoff": "A rebuild loses run history older than the last database backup."},
    {"id": "github", "name": "Mirror repositories so fixes can ship during a GitHub outage", "weeks": 2,
     "component": "github", "per_year": 4.0, "before": 120, "after": 10,
     "tradeoff": "A second remote is one more thing to keep in step and to secure."},
    {"id": "access", "name": "Harden access for AI tools with short-lived roles", "weeks": 3,
     "component": "secrets", "per_year": 0.3, "before": 240, "after": 60,
     "tradeoff": "Engineers sign in more often; some scripts need rework."},
    {"id": "region", "name": "Second-region disaster recovery for the whole platform", "weeks": 10,
     "component": "network", "per_year": 0.1, "before": 480, "after": 120,
     "tradeoff": "Large standing cost and drills, for a rare failure at a firm of about 50 people."},
]
