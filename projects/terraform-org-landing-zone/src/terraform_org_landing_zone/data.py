"""Domain constants, the seeded request and change definitions for the landing-zone planner."""

from __future__ import annotations

import copy
import re
from typing import Any

US_REGIONS = ("us-east-1", "us-east-2", "us-west-1", "us-west-2")
REGIONS = (*US_REGIONS, "eu-west-1", "eu-central-1")
ENVIRONMENTS = ("dev", "staging", "prod")
DATA_CLASSES = ("regulated", "internal", "public")

CORE_ACCOUNTS = (
    ("management", "Root", "management, billing and account factory only"),
    ("log-archive", "Security", "organization CloudTrail and immutable log storage"),
    ("security-audit", "Security", "GuardDuty, Security Hub and compliance evidence"),
    ("network", "Infrastructure", "Transit Gateway, VPN/IPsec to sites, Route 53"),
    ("shared-services", "Infrastructure", "CI runners, artifact registry, shared ECR"),
)
PROD_OU = "Workloads/Prod"
NONPROD_OU = "Workloads/NonProd"

BASELINE_SCPS = (
    "DenyLeaveOrganization",
    "DenyDisableCloudTrail",
    "DenyBillingChanges",
    "RequireIMDSv2",
)
REGION_SCP = "DenyOutsideApprovedRegions"

MODULE_VERSIONS = {
    "state-backend": "v2.3.0",
    "service-baseline": "v2.4.0",
    "network-baseline": "v1.8.0",
}
MODULE_SOURCE = "git::https://example.com/terraform-modules.git//modules/{}?ref={}"
TERRAFORM_VERSION = ">= 1.10.0"
AWS_PROVIDER_VERSION = "~> 5.60"

# Option values changed by the seeded gaps and their fixes.
DEFAULT_REQUEST: dict[str, Any] = {
    "service": "telemetry-ingest",
    "environments": ["dev", "staging", "prod"],
    "region": "us-east-2",
    "data_class": "regulated",
    "needs_vpc": True,
    "extra_services": 0,
    # options (the seeded landing zone starts with these gaps)
    "account_model": "shared-account",  # shared-account | per-env-accounts
    "state_location": "management",  # management | workload-accounts
    "state_encryption": "AES256",  # AES256 | aws:kms
    "state_lock": "none",  # none | s3-native | dynamodb
    "state_bucket_hardened": False,
    "org_cloudtrail": False,
    "region_scp": False,
    "iam_wildcard": True,
}

# change id -> option set by that change
CHANGES: dict[str, list[Any]] = {
    "account:move-prod-now": ["account_model", "per-env-accounts"],
    "account:stand-up-prod": ["account_model", "per-env-accounts"],
    "state:per-account-bucket": ["state_location", "workload-accounts"],
    "state:cmk": ["state_encryption", "aws:kms"],
    "state:lockfile": ["state_lock", "s3-native"],
    "state:lockfile-dynamodb": ["state_lock", "dynamodb"],
    "state:harden-bucket": ["state_bucket_hardened", True],
    "org:cloudtrail": ["org_cloudtrail", True],
    "org:region-scp": ["region_scp", True],
    "iam:narrow-role": ["iam_wildcard", False],
}

# findings a fix resolves, for convergence checks
SAFE_FIXES = (
    "account:stand-up-prod",
    "state:per-account-bucket",
    "state:cmk",
    "state:lockfile",
    "state:harden-bucket",
    "org:cloudtrail",
    "org:region-scp",
    "iam:narrow-role",
)

SLUG = re.compile(r"^[a-z][a-z0-9-]{1,24}$")


class ConfigError(ValueError):
    pass


def validate(req: dict[str, Any]) -> dict[str, Any]:
    service = str(req.get("service", "")).strip().lower()
    if not SLUG.match(service):
        raise ConfigError("service must be 2-25 lowercase letters, digits or dashes")
    envs = list(req.get("environments", []))
    if not envs or any(e not in ENVIRONMENTS for e in envs) or len(set(envs)) != len(envs):
        raise ConfigError("environments must be a non-empty subset of dev, staging, prod")
    region = str(req.get("region", ""))
    if region not in REGIONS:
        raise ConfigError("region is not in the supported region list")
    dc = str(req.get("data_class", ""))
    if dc not in DATA_CLASSES:
        raise ConfigError("data_class must be regulated, internal or public")
    try:
        extra = int(req.get("extra_services", 0))
    except (TypeError, ValueError):
        raise ConfigError("extra_services must be a number from 0 to 5") from None
    if not 0 <= extra <= 5:
        raise ConfigError("extra_services must be a number from 0 to 5")
    return {
        **DEFAULT_REQUEST,
        **{k: req.get(k, v) for k, v in DEFAULT_REQUEST.items()},
        "service": service,
        "environments": envs,
        "region": region,
        "data_class": dc,
        "needs_vpc": bool(req.get("needs_vpc", True)),
        "extra_services": extra,
    }


def seed(req: dict[str, Any] | None = None) -> dict[str, Any]:
    cfg = copy.deepcopy(DEFAULT_REQUEST)
    if req:
        cfg = validate({**cfg, **req})
    return cfg


def clone(cfg: dict[str, Any]) -> dict[str, Any]:
    return copy.deepcopy(cfg)


def apply(cfg: dict[str, Any], change: str) -> dict[str, Any]:
    if change not in CHANGES:
        raise KeyError(change)
    opt, value = CHANGES[change]
    out = clone(cfg)
    out[opt] = value
    return out
