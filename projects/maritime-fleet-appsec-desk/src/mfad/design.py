"""Secure design review: each check reads one declared design fact, names the secure pattern and the
question to ask the author. A fact set to "n/a" is not part of that design and is skipped."""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any

from . import data

WEIGHT = {"critical": 10, "high": 5, "medium": 2}
ORDER = {"critical": 0, "high": 1, "medium": 2}


def _in(*allowed: Any):
    return lambda v: v in allowed


@dataclass(frozen=True)
class Check:
    id: str
    title: str
    severity: str
    fact: str
    ok: Any
    pattern: str
    question: str


CHECKS = [
    Check("threat_model", "Threat model reviewed before build", "critical", "threat_model",
          _in("updated"),
          "A dated threat model linked from the design ticket, with accepted risks owned and signed.",
          "Where is the threat model, and which risks are accepted rather than fixed?"),
    Check("caller_auth", "Every caller proves who it is", "critical", "auth",
          _in("mtls", "oidc-mfa"),
          "mTLS between vessel, uplink and cloud tiers; OIDC with MFA for staff; short-lived audience-bound tokens.",
          "Who calls this service, and how does it prove its identity?"),
    Check("object_authz", "Authorization checks the object, not only the role", "critical", "object_authz",
          _in("per-object"),
          "Every query scoped to the caller's fleet; cross-fleet object tests run in CI.",
          "How do you stop fleet A reading or commanding fleet B's vessels and voyages?"),
    Check("command_signing", "Vessel commands carry a nonce, expiry and signature", "critical", "command_signing",
          _in("nonce-expiry-sig", "n/a"),
          "Sign commands with a per-vessel key; include a nonce, expiry and sequence; reject replays on the device.",
          "What stops a captured command from being replayed tomorrow?"),
    Check("secrets_source", "Signing keys and secrets live in a vault or KMS", "critical", "secrets_source",
          _in("vault"),
          "Secrets in a managed vault or KMS, short-lived, rotated within 90 days; never in source or env files.",
          "Where do the signing keys and tokens come from, and who can read them?"),
    Check("input_validation", "Untrusted payloads are schema-validated at the boundary", "high", "input_validation",
          _in("schema"),
          "Strict schemas at the boundary; parameterised queries; no deserialisation of untrusted blobs.",
          "Which fields come straight from the network, and what validates them?"),
    Check("field_protection", "Sensitive vessel and voyage fields are encrypted at field level", "high", "field_protection",
          _in("field-encrypted"),
          "Envelope encryption with a per-fleet data key; no plaintext in backups or exports.",
          "Which fields are sensitive, and what protects them in a database dump?"),
    Check("transport", "Traffic is TLS and internal calls use mTLS", "high", "transport",
          _in("tls", "mtls"),
          "TLS 1.2+ in transit; mTLS between internal tiers and over the satellite link.",
          "Which internal or satellite calls are not encrypted?"),
    Check("token_validation", "Session tokens are verified against a pinned algorithm", "high", "token_validation",
          _in("pinned"),
          "Pin the accepted algorithm and issuer; reject alg-none or unsigned tokens; verify audience.",
          "How does the service verify a session token, and which algorithms does it accept?"),
    Check("audit_log", "Command and data actions land in a hash-chained audit log", "high", "audit_log",
          _in("hash-chain", "n/a"),
          "Append-only, hash-chained audit log shipped off-host; alert on sequence gaps.",
          "Which actions are audited, and where is the log anchored?"),
    Check("ci_scans", "Blocking scans cover static analysis, secrets, dependencies and DAST", "high", "ci_scans",
          lambda v: isinstance(v, list) and set(data.REQUIRED_SCANS) <= set(v),
          "Blocking SAST (CodeQL-style), secret scanning, SCA and authenticated DAST before deploy.",
          "Which scans gate this service's pipeline, and which only report?"),
    Check("update_signing", "Edge updates are signed and verified on the device", "high", "update_signing",
          _in(True, "n/a"),
          "Signed OTA bundles per vessel, verified against a burned-in key; anti-rollback counter.",
          "How does an edge agent know an update came from you?"),
    Check("egress_allowlist", "Outbound requests go to an allowlisted set of hosts", "medium", "egress_allowlist",
          _in(True),
          "Allowlisted outbound hosts and paths; metadata and link-local ranges blocked.",
          "Which outbound hosts can this service call, and who approves changes?"),
    Check("rate_limit", "Caller and vessel rate limits are enforced", "medium", "rate_limit",
          _in(True),
          "Per-caller and per-vessel quotas with exponential backoff on failures.",
          "What happens when a caller floods login or command endpoints?"),
    Check("dependency_pinning", "Dependencies are pinned by hash and verified", "medium", "dependency_pinning",
          _in(True),
          "Pinned dependencies with hashes; dependency review blocks high and critical advisories.",
          "How are dependency updates reviewed before they reach production?"),
    Check("log_redaction", "Logs redact authorization headers and tokens", "medium", "log_redaction",
          _in(True),
          "Structured logging with a redaction filter for Authorization, cookies and token fields.",
          "What stops a bearer token or device key from landing in a log line?"),
    Check("debug_endpoints", "Debug and admin routes are absent from production builds", "medium", "debug_endpoints",
          _in(False),
          "Debug routes stripped from production builds; admin routes behind SSO and network policy.",
          "Which debug or admin routes exist in the deployed build?"),
    Check("default_creds", "Devices have unique identities, not shared default credentials", "high", "default_creds",
          _in(False),
          "Per-device certificates enrolled at manufacture; no shared default login.",
          "What credential ships on a new device, and can it be reused on another one?"),
]


def _read(v: Any) -> str:
    if v is None:
        return "not stated"
    return json.dumps(v) if not isinstance(v, str) else v


def review(facts: dict[str, Any] | None) -> dict[str, Any]:
    facts = facts if isinstance(facts, dict) else {}
    findings: list[dict[str, Any]] = []
    passed: list[str] = []
    skipped: list[str] = []
    for check in CHECKS:
        value = facts.get(check.fact)
        if value == "n/a":
            skipped.append(check.id)
            continue
        if check.ok(value):
            passed.append(check.id)
            continue
        findings.append({
            "id": check.id, "title": check.title, "severity": check.severity, "fact": check.fact,
            "read": f"{check.fact}: {_read(value)}", "pattern": check.pattern, "question": check.question,
        })
    findings.sort(key=lambda f: (ORDER[f["severity"]], f["id"]))
    crit = sum(f["severity"] == "critical" for f in findings)
    high = sum(f["severity"] == "high" for f in findings)
    if crit or high >= 3:
        verdict = "HOLD"
    elif findings:
        verdict = "SHIP WITH CONDITIONS"
    else:
        verdict = "SHIP"
    score = sum(WEIGHT[f["severity"]] for f in findings)
    return {
        "verdict": verdict,
        "score": score,
        "checks_run": len(CHECKS) - len(skipped),
        "findings": findings,
        "passed": passed,
        "skipped": skipped,
        "counts": {"critical": crit, "high": high,
                   "medium": sum(f["severity"] == "medium" for f in findings)},
    }


def samples_for_api() -> dict[str, Any]:
    return data.DESIGN_SAMPLES
