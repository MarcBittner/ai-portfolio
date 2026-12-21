"""Synthetic two-account AWS inventory (documentation-range IPs, fake ids)."""

import copy

SAMPLE = {
    "accounts": [
        {"id": "111111111111", "name": "prod-clinical", "cloudtrail_all_regions": True,
         "root_mfa": True},
        {"id": "222222222222", "name": "analytics-sandbox", "cloudtrail_all_regions": False,
         "root_mfa": False},
    ],
    "resources": [
        {"id": "sg-web", "type": "security_group", "account": "111111111111",
         "ingress": [{"cidr": "0.0.0.0/0", "port": 443}]},
        {"id": "sg-bastion", "type": "security_group", "account": "111111111111",
         "ingress": [{"cidr": "0.0.0.0/0", "port": 22}]},
        {"id": "i-api", "type": "ec2_instance", "account": "111111111111",
         "security_groups": ["sg-web"], "role": "role-api", "imdsv2_required": True,
         "vulnerable_packages": []},
        {"id": "i-jump", "type": "ec2_instance", "account": "111111111111",
         "security_groups": ["sg-bastion"], "role": "role-jump", "imdsv2_required": False,
         "vulnerable_packages": ["openssl-3.0.2 (CVE-class: remote code execution)"]},
        {"id": "role-api", "type": "iam_role", "account": "111111111111",
         "allows": [{"actions": ["s3:GetObject"], "resources": ["bucket-static"]}]},
        {"id": "role-jump", "type": "iam_role", "account": "111111111111",
         "allows": [{"actions": ["*"], "resources": ["*"]}]},
        {"id": "bucket-static", "type": "s3_bucket", "account": "111111111111",
         "public": False, "encrypted": True, "data": "public-assets"},
        {"id": "bucket-phi-exports", "type": "s3_bucket", "account": "111111111111",
         "public": False, "encrypted": False, "data": "phi"},
        {"id": "db-imaging", "type": "rds_instance", "account": "111111111111",
         "publicly_accessible": False, "encrypted": True, "data": "phi"},
        {"id": "bucket-analysis-share", "type": "s3_bucket", "account": "222222222222",
         "public": True, "encrypted": True, "data": "phi"},
        {"id": "db-scratch", "type": "rds_instance", "account": "222222222222",
         "publicly_accessible": True, "encrypted": False, "data": "internal"},
    ],
}


def sample() -> dict:
    return copy.deepcopy(SAMPLE)
