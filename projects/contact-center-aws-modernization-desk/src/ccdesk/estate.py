"""Invented sample estates: one contact center AI stack per client, built by hand in the AWS console."""

CLIENTS = {
    "retail": {
        "name": "Retail client contact center", "slug": "retail", "region": "us-east-1", "dr_region": "us-west-2",
        "profile": "standard", "bucket": "example-retail-call-recordings",
    },
    "health": {
        "name": "Health insurer contact center (regulated)", "slug": "health", "region": "us-gov-west-1",
        "dr_region": "us-gov-east-1", "profile": "regulated", "bucket": "example-health-call-recordings",
    },
}

PROFILES = {
    "standard": {"az_count": 2, "backup_days": 14, "log_days": 90, "recording_days": 365},
    "regulated": {"az_count": 3, "backup_days": 35, "log_days": 365, "recording_days": 2190},
}

HOURS = 730
PRICE_HOUR = {"m5.4xlarge": 0.768, "m5.2xlarge": 0.384, "c5.4xlarge": 0.68, "r5.2xlarge": 0.504, "r5.xlarge": 0.252}

SERVERS = [
    {"host": "transcribe-01", "role": "Live speech-to-text", "type": "m5.4xlarge", "vcpu": 16, "peak_cpu": 18,
     "disk_gb": 500, "app": True},
    {"host": "assist-api-01", "role": "Agent-assist API", "type": "m5.2xlarge", "vcpu": 8, "peak_cpu": 22,
     "disk_gb": 200, "app": True},
    {"host": "summary-01", "role": "After-call summaries", "type": "c5.4xlarge", "vcpu": 16, "peak_cpu": 12,
     "disk_gb": 200, "app": True},
    {"host": "pg-01", "role": "PostgreSQL, installed by hand", "type": "r5.2xlarge", "vcpu": 8, "peak_cpu": 31,
     "disk_gb": 1000, "app": False},
    {"host": "redis-01", "role": "Live call session state", "type": "r5.xlarge", "vcpu": 4, "peak_cpu": 14,
     "disk_gb": 100, "app": False},
]

FINDINGS = [
    ("Security", "High", "SSH security group", "Port 22 is open to 0.0.0.0/0",
     "No SSH. Services run on EKS in private subnets"),
    ("Security", "High", "IAM role app-role", "Policy allows every action on every resource",
     "Pod role limited to one bucket and one key"),
    ("Security", "High", "Recordings bucket", "Block Public Access is off", "Public access blocked, customer KMS key"),
    ("Security", "High", "pg-01", "Database disk is not encrypted", "RDS with a rotating KMS key"),
    ("Resilience", "High", "pg-01", "No automated backup", "Point-in-time recovery plus copies in a second region"),
    ("Resilience", "High", "All five servers", "Everything sits in one availability zone",
     "EKS, RDS and Redis spread across zones"),
    ("Resilience", "Medium", "redis-01", "One node: a restart drops live call state", "Primary and replica with failover"),
    ("Cost", "Medium", "summary-01", "16 vCPU, 12% busy at peak", "Shares a right-sized node group"),
    ("Cost", "Medium", "transcribe-01", "16 vCPU, 18% busy at peak", "Shares a right-sized node group"),
]
