"""Run one automated check against one recorded API response. A failed check is a finding; an unreadable response is an error."""

from __future__ import annotations

from typing import Any

from .catalog import TESTS


def _rows(body: Any, keys: tuple[str, ...]) -> list[dict[str, Any]] | None:
    if not isinstance(body, list) or not body:
        return None
    if not all(isinstance(r, dict) and all(k in r for k in keys) for r in body):
        return None
    return body


def _mfa(rows: list[dict[str, Any]]) -> list[str]:
    return [f"{r['user']} has a console password and no MFA" for r in rows if r["password_enabled"] and not r["mfa_active"]]


def _s3(rows: list[dict[str, Any]]) -> list[str]:
    return [f"bucket {r['name']} has no default encryption" for r in rows if not r["sse"]]


def _trail(rows: list[dict[str, Any]]) -> list[str]:
    return [] if any(r["multi_region"] and r["log_validation"] for r in rows) else ["no multi-region trail with log validation"]


def _azure(rows: list[dict[str, Any]]) -> list[str]:
    return [f"storage account {r['name']} allows HTTP or TLS below 1.2" for r in rows if not (r["https_only"] and r["min_tls"] >= "1.2")]


def _ca(rows: list[dict[str, Any]]) -> list[str]:
    ok = any(r["state"] == "enabled" and r["requires_mfa"] and r["scope"] == "all_users" for r in rows)
    return [] if ok else ["no enabled policy requires MFA for all users"]


def _okta_pol(rows: list[dict[str, Any]]) -> list[str]:
    ok = any(r["status"] == "ACTIVE" and r["factor_required"] for r in rows)
    return [] if ok else ["no active sign-on policy requires a second factor"]


def _okta_users(rows: list[dict[str, Any]]) -> list[str]:
    return [f"{r['login']} is terminated in the HR system but still active" for r in rows if r["hris_terminated"] and r["status"] == "ACTIVE"]


def _gh_branches(rows: list[dict[str, Any]]) -> list[str]:
    return [f"{r['repo']}: default branch unprotected or no required review" for r in rows if not (r["default_branch_protected"] and r["required_reviews"] >= 1)]


def _gl(rows: list[dict[str, Any]]) -> list[str]:
    return [f"{r['path']}: default branch unprotected or no required approval" for r in rows if not (r["protected_default"] and r["approvals_required"] >= 1)]


def _jamf(rows: list[dict[str, Any]]) -> list[str]:
    return [f"{r['name']} has no FileVault" for r in rows if not r["filevault"]]


_ROWS = {
    "aws.mfa": (("user", "password_enabled", "mfa_active"), _mfa),
    "aws.s3_encryption": (("name", "sse"), _s3),
    "aws.cloudtrail": (("name", "multi_region", "log_validation"), _trail),
    "azure.storage_tls": (("name", "https_only", "min_tls"), _azure),
    "entra.ca_mfa": (("name", "state", "requires_mfa", "scope"), _ca),
    "okta.mfa_policy": (("name", "status", "factor_required"), _okta_pol),
    "okta.deprovision": (("login", "status", "hris_terminated"), _okta_users),
    "github.branch_protection": (("repo", "default_branch_protected", "required_reviews"), _gh_branches),
    "gitlab.branch_protection": (("path", "protected_default", "approvals_required"), _gl),
    "jamf.disk_encryption": (("name", "filevault"), _jamf),
}


def evaluate_test(test_id: str, sample: dict[str, Any] | None) -> dict[str, Any]:
    """outcome: pass | fail (customer finding) | error (check could not run)."""
    key = TESTS[test_id]["sample"]
    if sample is None:
        return {"outcome": "error", "reason": "no_sample", "detail": f"no recorded response for {key}", "findings": []}
    if sample.get("status") != 200:
        return {"outcome": "error", "reason": "http_error", "detail": f"{key} returned HTTP {sample.get('status')}", "findings": []}
    body = sample.get("body")
    if test_id == "github.org_2fa":
        if not isinstance(body, dict) or "two_factor_requirement_enabled" not in body:
            return {"outcome": "error", "reason": "malformed", "detail": f"{key} body has an unexpected shape", "findings": []}
        findings = [] if body["two_factor_requirement_enabled"] else ["two-factor is not required for members"]
    else:
        keys, fn = _ROWS[test_id]
        rows = _rows(body, keys)
        if rows is None:
            return {"outcome": "error", "reason": "malformed", "detail": f"{key} body has an unexpected shape", "findings": []}
        findings = fn(rows)
    return {"outcome": "fail" if findings else "pass", "reason": "", "detail": "; ".join(findings) or "all records pass", "findings": findings}
