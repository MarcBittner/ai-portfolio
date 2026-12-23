"""Invented resources, reservations, prices and a Terraform plan. No real program or billing data."""

MONTH = "November"
DAYS_ELAPSED = 20
DAYS_IN_MONTH = 30

WORK_ORDERS = {
    "WO-001": "Data ingest",
    "WO-002": "Analytics notebooks",
    "WO-003": "Partner sharing",
    "WO-004": "Search and catalog",
}

REQUIRED_TAGS = ("WorkOrder", "ImpactLevel", "Owner")


def _r(rid, cloud, service, kind, level, cost, hours, tb, wo, owner="platform", env=None, tag_level=True):
    tags = {}
    if wo:
        tags["WorkOrder"] = wo
    if tag_level:
        tags["ImpactLevel"] = level
    if owner:
        tags["Owner"] = owner
    return {
        "id": rid,
        "cloud": cloud,
        "service": service,
        "kind": kind,
        "data_level": level,
        "env": env or f"{cloud} {level}",
        "cost_to_date": cost,
        "vcpu_hours": hours,
        "storage_tb": tb,
        "tags": tags,
    }


RESOURCES = [
    _r("eks-ingest-nodes", "AWS", "EKS node group", "compute", "IL4", 14200, 61400, 0.0, "WO-001"),
    _r("s3-raw-landing", "AWS", "S3", "storage", "IL4", 3900, 0, 182.0, "WO-001"),
    _r("msk-event-bus", "AWS", "MSK", "compute", "IL4", 5200, 8600, 6.5, "WO-001"),
    _r("aks-notebooks", "Azure", "AKS node pool", "compute", "IL2", 11800, 44200, 0.0, "WO-002", env="Azure IL5"),
    _r("adls-curated", "Azure", "Data Lake Storage", "storage", "IL4", 2700, 0, 96.0, "WO-002"),
    _r("vm-gpu-training", "Azure", "GPU virtual machine", "compute", "IL4", 8900, 3900, 0.0, None, owner=""),
    _r("eks-partner-gateway", "AWS", "EKS node group", "compute", "IL5", 9600, 30100, 0.0, "WO-003", env="AWS IL4"),
    _r("s3-release-staging", "AWS", "S3", "storage", "IL5", 1400, 0, 41.0, "WO-003"),
    _r("opensearch-catalog", "AWS", "OpenSearch", "compute", "IL4", 7300, 14400, 12.0, "WO-004"),
    _r("rds-catalog-meta", "AWS", "RDS PostgreSQL", "compute", "IL4", 3100, 2900, 2.0, "WO-004", tag_level=False),
    _r("ebs-orphaned-volumes", "AWS", "EBS", "storage", "IL2", 1250, 0, 22.0, None),
]

RESERVATIONS = [
    {"cloud": "AWS", "work_order": "WO-001", "committed_vcpu_hours": 90000, "rate": 0.14},
    {"cloud": "Azure", "work_order": "WO-002", "committed_vcpu_hours": 72000, "rate": 0.17},
    {"cloud": "AWS", "work_order": "WO-003", "committed_vcpu_hours": 60000, "rate": 0.19},
    {"cloud": "AWS", "work_order": "WO-004", "committed_vcpu_hours": 26000, "rate": 0.16},
]

# Monthly price of the same workload in each environment, as a multiple of its IL4 price.
LEVEL_PRICE = {"IL2": 0.78, "IL4": 1.0, "IL5": 1.22}

SAMPLE_PLAN = {
    "resource_changes": [
        {
            "address": "aws_security_group_rule.bastion_ssh",
            "type": "aws_security_group_rule",
            "change": {"after": {"type": "ingress", "from_port": 22, "to_port": 22, "cidr_blocks": ["0.0.0.0/0"]}},
        },
        {
            "address": "aws_iam_policy.analyst",
            "type": "aws_iam_policy",
            "change": {"after": {"policy": '{"Statement":[{"Effect":"Allow","Action":"*","Resource":"*"}]}'}},
        },
        {
            "address": "aws_vpc_peering_connection.partner_to_mission",
            "type": "aws_vpc_peering_connection",
            "change": {"after": {"tags": {"SourceLevel": "IL5", "PeerLevel": "IL2"}}},
        },
        {
            "address": "aws_s3_bucket_server_side_encryption_configuration.landing",
            "type": "aws_s3_bucket_server_side_encryption_configuration",
            "change": {"after": {"rule": [{"apply_server_side_encryption_by_default": [{"sse_algorithm": "aws:kms"}]}]}},
        },
        {
            "address": "azurerm_storage_account.curated",
            "type": "azurerm_storage_account",
            "change": {"after": {"min_tls_version": "TLS1_0", "public_network_access_enabled": True}},
        },
    ]
}
