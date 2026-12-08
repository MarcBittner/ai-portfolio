"""Three synthetic prospects: recorded API responses, discovery notes and connector logs. All fictional."""

from __future__ import annotations

import copy
from typing import Any

from .catalog import TESTS


def _ok(body: Any) -> dict[str, Any]:
    return {"status": 200, "body": body}


def _grants(systems: list[str], skip: tuple[str, ...] = ()) -> dict[str, list[str]]:
    g: dict[str, list[str]] = {}
    for t in TESTS.values():
        if t["connector"] in systems:
            for s in t["scopes"]:
                if s not in skip:
                    g.setdefault(t["connector"], [])
                    if s not in g[t["connector"]]:
                        g[t["connector"]].append(s)
    return g


MERIDIAN = {
    "id": "meridian",
    "name": "Meridian Payments",
    "profile": "Series D payments company, 900 staff, SOC 2 Type II renewal plus ISO 27001 for a new bank partner",
    "frameworks": ["soc2", "iso27001"],
    "systems": [
        {"id": "sys-aws", "connector": "aws", "detail": "6 accounts under one organization"},
        {"id": "sys-okta", "connector": "okta", "detail": "workforce SSO, 920 users"},
        {"id": "sys-github", "connector": "github", "detail": "one organization, 140 repositories"},
        {"id": "sys-jamf", "connector": "jamf", "detail": "620 managed MacBooks"},
        {"id": "sys-lms", "connector": "", "detail": "security training in a spreadsheet"},
    ],
    "notes": [
        {"id": "n1", "text": "Audit window opens in 9 weeks; last year's evidence took three people a month to collect."},
        {"id": "n2", "text": "Security lead is the technical champion and wants read-only access only."},
        {"id": "n3", "text": "Security training is tracked in a spreadsheet owned by People Ops."},
        {"id": "n4", "text": "A competing tool was trialled last quarter and stalled on AWS permissions."},
    ],
    "samples": {
        "aws.credential_report": _ok([
            {"user": "a.kim", "password_enabled": True, "mfa_active": True},
            {"user": "r.osei", "password_enabled": True, "mfa_active": True},
            {"user": "deploy-bot", "password_enabled": False, "mfa_active": False},
        ]),
        "aws.s3_buckets": _ok([
            {"name": "mer-ledger-archive", "sse": "aws:kms"},
            {"name": "mer-exports", "sse": "AES256"},
        ]),
        "aws.cloudtrail": _ok([{"name": "org-trail", "multi_region": True, "log_validation": True}]),
        "okta.policies": _ok([
            {"name": "Default sign-on", "status": "ACTIVE", "factor_required": True},
        ]),
        "okta.users": _ok([
            {"login": "j.novak", "status": "ACTIVE", "hris_terminated": False},
            {"login": "p.diaz", "status": "DEPROVISIONED", "hris_terminated": True},
        ]),
        "github.branches": _ok([
            {"repo": "ledger-core", "default_branch_protected": True, "required_reviews": 2},
            {"repo": "web", "default_branch_protected": True, "required_reviews": 1},
        ]),
        "github.org": _ok({"two_factor_requirement_enabled": True}),
        "jamf.computers": _ok([
            {"name": "mbp-0141", "filevault": True},
            {"name": "mbp-0142", "filevault": True},
        ]),
    },
    "logs": {
        "aws": [
            "2026-12-02T14:03:11Z sts:AssumeRole arn:aws:iam::111122223333:role/poc-readonly 200 OK",
            "2026-12-02T14:03:12Z iam:GetCredentialReport 200 OK",
            "2026-12-02T14:03:13Z s3:GetEncryptionConfiguration 200 OK",
        ],
        "github": ["2026-12-02T14:05:40Z GET /repos/meridian/web/branches/main/protection 200 OK"],
    },
}
MERIDIAN["granted"] = _grants(["aws", "okta", "github", "jamf"])

TALLGRASS = {
    "id": "tallgrass",
    "name": "Tallgrass Clinical",
    "profile": "Healthcare scheduling SaaS, 240 staff, HIPAA attestation requested by two hospital customers, SOC 2 next",
    "frameworks": ["hipaa", "soc2"],
    "systems": [
        {"id": "sys-azure", "connector": "azure", "detail": "two subscriptions, storage and managed databases"},
        {"id": "sys-entra", "connector": "entra", "detail": "single tenant, conditional access in use"},
        {"id": "sys-gitlab", "connector": "gitlab", "detail": "self-managed group, 60 projects"},
        {"id": "sys-hr", "connector": "", "detail": "HR system with no connector in the catalog"},
    ],
    "notes": [
        {"id": "n1", "text": "Two hospital customers asked for a HIPAA attestation before renewing."},
        {"id": "n2", "text": "Developers use personal laptops; there is no device management."},
        {"id": "n3", "text": "Leavers are removed by hand from Entra, usually within a week."},
        {"id": "n4", "text": "The platform team is two people; the Azure admin is on the call."},
    ],
    "samples": {
        "azure.storage": _ok([
            {"name": "tgphiarchive", "https_only": True, "min_tls": "1.2"},
            {"name": "tgexports", "https_only": True, "min_tls": "1.2"},
        ]),
        "entra.ca_policies": _ok([
            {"name": "Require MFA", "state": "enabled", "requires_mfa": True, "scope": "all_users"},
        ]),
        "gitlab.projects": _ok([
            {"path": "platform/api", "protected_default": True, "approvals_required": 1},
            {"path": "platform/scheduler", "protected_default": True, "approvals_required": 0},
        ]),
    },
    "logs": {
        "entra": ["2026-12-03T09:12:02Z Graph GET /identity/conditionalAccess/policies 200 OK"],
    },
}
TALLGRASS["granted"] = _grants(["azure", "entra", "gitlab"])

HARBORVIEW = {
    "id": "harborview",
    "name": "Harborview Logistics",
    "profile": "Freight software, 1,400 staff, enterprise procurement requires SOC 2 and ISO 27001 within the quarter",
    "frameworks": ["soc2", "iso27001"],
    "systems": [
        {"id": "sys-aws", "connector": "aws", "detail": "31 accounts; a service control policy restricts IAM"},
        {"id": "sys-okta", "connector": "okta", "detail": "workforce SSO"},
        {"id": "sys-github", "connector": "github", "detail": "enterprise organization with SAML single sign-on enforced"},
    ],
    "notes": [
        {"id": "n1", "text": "Cloud platform team enforces an organization-wide SCP that blocks most IAM read actions outside the security account."},
        {"id": "n2", "text": "GitHub organization enforces SAML single sign-on; the proof-of-value used an engineer's personal token."},
        {"id": "n3", "text": "Procurement deadline is tied to a signed enterprise contract."},
        {"id": "n4", "text": "Okta is managed by IT; the security team has a read-only admin."},
    ],
    "samples": {
        "aws.credential_report": {
            "status": 403,
            "body": {"error": "AccessDenied"},
        },
        "aws.s3_buckets": _ok([
            {"name": "hv-manifests", "sse": "aws:kms"},
            {"name": "hv-scans", "sse": ""},
        ]),
        "aws.cloudtrail": _ok([{"name": "org-trail", "multi_region": True, "log_validation": True}]),
        "okta.policies": _ok([
            {"name": "Default sign-on", "status": "ACTIVE", "factor_required": True},
        ]),
        "okta.users": _ok([
            {"login": "s.holt", "status": "ACTIVE", "hris_terminated": True},
            {"login": "m.vega", "status": "ACTIVE", "hris_terminated": False},
        ]),
        "github.branches": {"status": 403, "body": {"message": "SAML enforcement"}},
        "github.org": _ok({"two_factor_requirement_enabled": True}),
    },
    "logs": {
        "aws": [
            "2026-12-04T17:21:08Z sts:AssumeRole arn:aws:iam::444455556666:role/poc-readonly 200 OK",
            "2026-12-04T17:21:09Z iam:GenerateCredentialReport 403 AccessDenied: User: arn:aws:sts::444455556666:assumed-role/poc-readonly/poc is not authorized to perform: iam:GenerateCredentialReport with an explicit deny in a service control policy",
            "2026-12-04T17:21:09Z s3:GetEncryptionConfiguration 200 OK",
        ],
        "github": [
            "2026-12-04T17:24:51Z GET /repos/harborview/dispatch/branches/main/protection 403",
            '2026-12-04T17:24:51Z {"message":"Resource protected by organization SAML enforcement. You must grant your Personal Access token access to this organization."}',
            "2026-12-04T17:24:52Z X-GitHub-SSO: required; url=https://github.com/orgs/harborview/sso?authorization_request=redacted",
        ],
    },
}
HARBORVIEW["granted"] = _grants(["aws", "okta", "github"])

CUSTOMERS: dict[str, dict[str, Any]] = {c["id"]: c for c in (MERIDIAN, TALLGRASS, HARBORVIEW)}


def get_customer(cid: str) -> dict[str, Any]:
    return copy.deepcopy(CUSTOMERS[cid])


def customer_summary(c: dict[str, Any]) -> dict[str, Any]:
    return {"id": c["id"], "name": c["name"], "profile": c["profile"], "frameworks": c["frameworks"]}
