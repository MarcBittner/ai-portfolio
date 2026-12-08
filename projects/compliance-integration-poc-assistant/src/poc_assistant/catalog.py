"""What each connector can check, which framework controls a check supports, and the least-privilege scopes it needs."""

from __future__ import annotations

import re
from typing import Any

CONNECTORS: dict[str, dict[str, str]] = {
    "aws": {"category": "cloud", "auth": "cross-account IAM role with external id, read-only policy"},
    "azure": {"category": "cloud", "auth": "service principal with the Reader role on the subscription"},
    "entra": {"category": "identity", "auth": "app registration with admin consent"},
    "okta": {"category": "identity", "auth": "OAuth service app with read scopes"},
    "github": {"category": "version control", "auth": "GitHub App installation, read-only permissions"},
    "gitlab": {"category": "version control", "auth": "group access token, role Reporter, scope read_api"},
    "jamf": {"category": "endpoint", "auth": "API role with read privileges"},
}

TESTS: dict[str, dict[str, Any]] = {
    "aws.mfa": {
        "connector": "aws", "sample": "aws.credential_report",
        "title": "Console users have MFA",
        "scopes": ["iam:GenerateCredentialReport", "iam:GetCredentialReport"],
        "controls": {"soc2": ["CC6.1"], "iso27001": ["A.5.15"], "hipaa": ["164.312(d)"]},
    },
    "aws.s3_encryption": {
        "connector": "aws", "sample": "aws.s3_buckets",
        "title": "Storage buckets are encrypted at rest",
        "scopes": ["s3:ListAllMyBuckets", "s3:GetEncryptionConfiguration"],
        "controls": {"soc2": ["CC6.7"], "iso27001": ["A.8.24"], "hipaa": ["164.312(a)(2)(iv)"]},
    },
    "aws.cloudtrail": {
        "connector": "aws", "sample": "aws.cloudtrail",
        "title": "Audit trail is on in every region with log validation",
        "scopes": ["cloudtrail:DescribeTrails", "cloudtrail:GetTrailStatus"],
        "controls": {"soc2": ["CC7.2"], "iso27001": ["A.8.15"], "hipaa": ["164.312(b)"]},
    },
    "azure.storage_tls": {
        "connector": "azure", "sample": "azure.storage",
        "title": "Storage accounts require HTTPS and TLS 1.2",
        "scopes": ["Microsoft.Storage/storageAccounts/read"],
        "controls": {"soc2": ["CC6.7"], "iso27001": ["A.8.24"], "hipaa": ["164.312(a)(2)(iv)"]},
    },
    "entra.ca_mfa": {
        "connector": "entra", "sample": "entra.ca_policies",
        "title": "A conditional-access policy requires MFA for all users",
        "scopes": ["Policy.Read.All"],
        "controls": {"soc2": ["CC6.1"], "iso27001": ["A.5.15"], "hipaa": ["164.312(d)"]},
    },
    "okta.mfa_policy": {
        "connector": "okta", "sample": "okta.policies",
        "title": "An active sign-on policy requires a second factor",
        "scopes": ["okta.policies.read"],
        "controls": {"soc2": ["CC6.1"], "iso27001": ["A.5.15"], "hipaa": ["164.312(d)"]},
    },
    "okta.deprovision": {
        "connector": "okta", "sample": "okta.users",
        "title": "Terminated employees are deactivated",
        "scopes": ["okta.users.read"],
        "controls": {"soc2": ["CC6.2"], "iso27001": ["A.5.18"], "hipaa": ["164.308(a)(3)"]},
    },
    "github.branch_protection": {
        "connector": "github", "sample": "github.branches",
        "title": "Default branches are protected and need a review",
        "scopes": ["administration:read", "metadata:read"],
        "controls": {"soc2": ["CC8.1"], "iso27001": ["A.8.32"], "hipaa": []},
    },
    "github.org_2fa": {
        "connector": "github", "sample": "github.org",
        "title": "The organization requires two-factor authentication",
        "scopes": ["members:read"],
        "controls": {"soc2": ["CC6.1"], "iso27001": ["A.5.15"], "hipaa": ["164.312(d)"]},
    },
    "gitlab.branch_protection": {
        "connector": "gitlab", "sample": "gitlab.projects",
        "title": "Default branches are protected and need an approval",
        "scopes": ["read_api"],
        "controls": {"soc2": ["CC8.1"], "iso27001": ["A.8.32"], "hipaa": []},
    },
    "jamf.disk_encryption": {
        "connector": "jamf", "sample": "jamf.computers",
        "title": "Managed laptops have full-disk encryption",
        "scopes": ["Read Computers"],
        "controls": {"soc2": ["CC6.7"], "iso27001": ["A.8.1", "A.8.24"], "hipaa": ["164.312(a)(2)(iv)"]},
    },
}

FRAMEWORKS: dict[str, dict[str, Any]] = {
    "soc2": {
        "name": "SOC 2 (Security)",
        "controls": {
            "CC1.4": "Security awareness training",
            "CC6.1": "Logical access and authentication",
            "CC6.2": "User provisioning and removal",
            "CC6.6": "Network boundary protection",
            "CC6.7": "Protection of data and devices",
            "CC7.2": "Security monitoring and logging",
            "CC8.1": "Change management",
        },
    },
    "iso27001": {
        "name": "ISO 27001:2022",
        "controls": {
            "A.5.15": "Access control",
            "A.5.18": "Access rights",
            "A.8.1": "User endpoint devices",
            "A.8.15": "Logging",
            "A.8.24": "Use of cryptography",
            "A.8.32": "Change management",
            "A.6.3": "Security awareness",
        },
    },
    "hipaa": {
        "name": "HIPAA Security Rule",
        "controls": {
            "164.308(a)(3)": "Workforce access management",
            "164.312(a)(2)(iv)": "Encryption and decryption",
            "164.312(b)": "Audit controls",
            "164.312(d)": "Person or entity authentication",
            "164.308(a)(5)": "Security awareness and training",
        },
    },
}

_WRITE_WORDS = {"put", "delete", "create", "update", "write", "modify", "attach", "manage", "*"}


def read_only(scope: str) -> bool:
    tokens = re.findall(r"[A-Z]?[a-z]+|\*", scope)
    return not any(t.lower() in _WRITE_WORDS for t in tokens)
