"""Design-review rubric for a key-management / signing service RFC.

Every verdict is computed from the structured design facts; the RFC prose is only used to
find claims the facts contradict.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

Design = dict[str, Any]
Result = tuple[bool, str, list[str]]
WEIGHT = {"critical": 10, "high": 6, "medium": 3}
SECURE_STORES = {"hsm", "enclave", "kms"}


@dataclass(frozen=True)
class Check:
    id: str
    title: str
    severity: str
    signoff: str
    question: str
    claim: str
    fn: Callable[[Design], Result]


def _g(d: Design, *path: str) -> Any:
    for p in path:
        d = d.get(p) if isinstance(d, dict) else None
    return d


def _export(d: Design) -> Result:
    if _g(d, "keys", "exportable"):
        return False, "Private keys can be exported from the secure boundary.", ["keys.exportable"]
    return True, "Keys are non-exportable.", []


def _store(d: Design) -> Result:
    s = _g(d, "keys", "storage")
    if s in SECURE_STORES:
        return True, f"Keys live in {s}.", []
    return False, f"Keys are held in '{s}', outside an HSM, enclave or managed KMS.", ["keys.storage"]


def _attest(d: Design) -> Result:
    if _g(d, "keys", "storage") != "enclave" or _g(d, "attestation", "verified_before_release"):
        return True, "Key release is gated on attestation (or not enclave-based).", []
    return False, "Enclave keys are released without verifying attestation of the code asking.", [
        "attestation.verified_before_release"]


def _quorum(d: Design) -> Result:
    n = _g(d, "signing", "approvals_required") or 1
    roles = set(_g(d, "signing", "approver_roles") or [])
    if n >= 2 and len(roles) >= 2:
        return True, f"{n} approvals from {len(roles)} distinct roles.", []
    return False, f"Signing needs {n} approval(s) from {len(roles)} role(s); one compromised role can move funds.", [
        "signing.approvals_required", "signing.approver_roles"]


def _policy(d: Design) -> Result:
    if _g(d, "policy", "default") == "deny":
        return True, "Policy engine denies by default.", []
    return False, f"Policy default is '{_g(d, 'policy', 'default')}': an unmatched request is allowed.", ["policy.default"]


def _override(d: Design) -> Result:
    o = _g(d, "policy", "admin_override") or {}
    if not o.get("exists") or (o.get("requires_quorum") and o.get("alerts")):
        return True, "No admin override, or it needs a quorum and raises an alert.", []
    return False, "An admin override bypasses policy without a quorum or an alert.", ["policy.admin_override"]


def _auth(d: Design) -> Result:
    s = d.get("signing") or {}
    if s.get("auth") == "mtls+signed" and s.get("replay_protection"):
        return True, "Requests are mutually authenticated, signed and replay-protected.", []
    return False, "Signing requests lack mutual auth with request signing, or replay protection.", [
        "signing.auth", "signing.replay_protection"]


def _rate(d: Design) -> Result:
    if _g(d, "signing", "rate_limit_per_key"):
        return True, "Per-key velocity limits exist.", []
    return False, "No per-key rate or velocity limit: a stolen credential can drain at full speed.", [
        "signing.rate_limit_per_key"]


def _tenant(d: Design) -> Result:
    if _g(d, "keys", "per_tenant"):
        return True, "Each tenant has its own key hierarchy.", []
    return False, "Tenants share a key hierarchy: one breach reaches every tenant.", ["keys.per_tenant"]


def _backup(d: Design) -> Result:
    b = d.get("backup") or {}
    t, teams = b.get("threshold") or 0, set(b.get("holder_teams") or [])
    if t >= 2 and len(teams) >= t:
        return True, f"{t}-of-{b.get('shares')} shares held by {len(teams)} separate teams.", []
    return False, f"Backup threshold {t} but shares sit with {len(teams)} team(s): one team can reassemble the key.", [
        "backup.threshold", "backup.holder_teams"]


def _restore(d: Design) -> Result:
    days = _g(d, "backup", "restore_drill_days")
    if days is not None and days <= 180:
        return True, f"Restore drill every {days} days.", []
    return False, "No restore drill within 180 days: the backup is unproven.", ["backup.restore_drill_days"]


def _rotation(d: Design) -> Result:
    r = d.get("rotation") or {}
    if r.get("days") and r["days"] <= 365 and r.get("runbook"):
        return True, f"Rotation every {r['days']} days with a runbook.", []
    return False, "No rotation schedule of 365 days or less, or no rotation runbook.", ["rotation.days", "rotation.runbook"]


def _audit(d: Design) -> Result:
    a = d.get("audit") or {}
    if a.get("append_only") and a.get("hash_chained") and a.get("external_sink"):
        return True, "Audit log is append-only, hash-chained and shipped off-box.", []
    miss = [k for k in ("append_only", "hash_chained", "external_sink") if not a.get(k)]
    return False, f"Audit log is missing: {', '.join(miss)}.", [f"audit.{k}" for k in miss]


def _logs(d: Design) -> Result:
    if _g(d, "logging", "redaction"):
        return True, "Log redaction is on.", []
    return False, "Logs are not scrubbed: key material and tokens can reach log storage.", ["logging.redaction"]


def _rollout(d: Design) -> Result:
    r = d.get("rollout") or {}
    if r.get("canary") and r.get("rollback_plan") and r.get("feature_flag"):
        return True, "Canary, feature flag and a rollback plan.", []
    miss = [k for k in ("canary", "rollback_plan", "feature_flag") if not r.get(k)]
    return False, f"Rollout is missing: {', '.join(miss)}.", [f"rollout.{k}" for k in miss]


def _supply(d: Design) -> Result:
    s = d.get("supply_chain") or {}
    if s.get("pinned") and s.get("signed_builds"):
        return True, "Dependencies pinned and builds signed.", []
    return False, "Dependencies are not pinned or builds are not signed.", ["supply_chain.pinned", "supply_chain.signed_builds"]


def _tests(d: Design) -> Result:
    t = d.get("testing") or {}
    if t.get("threat_model") and t.get("fuzz"):
        return True, "Threat model written and the parser fuzzed.", []
    miss = [k for k in ("threat_model", "fuzz") if not t.get(k)]
    return False, f"Missing: {', '.join(miss)}.", [f"testing.{k}" for k in miss]


def _incident(d: Design) -> Result:
    i = d.get("incident") or {}
    if i.get("oncall") and i.get("compromise_runbook") and (i.get("revoke_minutes") or 999) <= 60:
        return True, f"On-call, compromise runbook, revocation in {i['revoke_minutes']} min.", []
    return False, "No on-call, no key-compromise runbook, or revocation slower than 60 minutes.", [
        "incident.oncall", "incident.compromise_runbook", "incident.revoke_minutes"]


CHECKS: list[Check] = [
    Check("KEY-EXPORT", "Keys cannot be exported", "critical", "Security architect",
          "What stops an operator or a bug from reading a private key out of the boundary?",
          r"never leave|non-?exportable|cannot be exported|stay inside", _export),
    Check("KEY-STORE", "Keys held in HSM, enclave or KMS", "high", "Security architect",
          "Why is key material outside hardware-backed storage, and what is the threat model that allows it?",
          r"\b(hsm|enclave|kms)\b", _store),
    Check("ATTEST", "Attestation before key release", "high", "Security architect",
          "How does the enclave know the code asking for the key is the code we shipped?",
          r"attest", _attest),
    Check("QUORUM", "Signing needs a real quorum", "critical", "Second reviewer outside the author's team",
          "Which two people (or systems) in different roles must agree before a signature leaves?",
          r"two-person|dual control|n-of-m|multiple approvers|quorum", _quorum),
    Check("POLICY-DEFAULT", "Policy engine denies by default", "critical", "Security architect",
          "What happens to a request no rule matches?", r"deny[- ]by[- ]default|default[- ]deny", _policy),
    Check("POLICY-OVERRIDE", "No unguarded admin override", "high", "Security architect",
          "Who can override policy, and who is told when they do?", r"override|break-glass", _override),
    Check("AUTH", "Mutual auth, signed requests, replay protection", "high", "Security architect",
          "How is a replayed or forged signing request rejected?", r"mtls|replay|nonce", _auth),
    Check("RATE", "Per-key velocity limits", "medium", "SRE lead",
          "What is the most one stolen credential can sign in a minute?", r"rate limit|velocity", _rate),
    Check("TENANT", "Per-tenant key isolation", "high", "Security architect",
          "If one tenant's keys leak, which other tenants are exposed?", r"per-tenant|tenant isolation|isolated", _tenant),
    Check("BACKUP-SPLIT", "Backup shares split across teams", "high", "Compliance and legal",
          "Can any single team reassemble a key from the shares it holds?", r"shamir|shares|split", _backup),
    Check("RESTORE", "Restore drilled within 180 days", "high", "SRE lead",
          "When did we last restore a key from backup, end to end?", r"restore.*(tested|verified)|drill", _restore),
    Check("ROTATION", "Rotation schedule and runbook", "medium", "SRE lead",
          "What is the rotation interval and who has run the runbook?", r"rotat", _rotation),
    Check("AUDIT", "Tamper-evident audit log", "high", "Compliance and legal",
          "How would we detect that someone edited the audit log?", r"tamper|append-only|immutable|hash[- ]chain", _audit),
    Check("LOGS", "Logs never carry key material", "critical", "Security architect",
          "Which fields can reach logs, and who tested that none is a secret?",
          r"no (secrets?|key material).*log|redact|scrub", _logs),
    Check("ROLLOUT", "Canary, flag and rollback", "high", "SRE lead",
          "If the first canary signs wrongly, how fast do we roll back and what is already signed?",
          r"roll ?back|canary|feature flag", _rollout),
    Check("SUPPLY", "Pinned dependencies, signed builds", "medium", "Security architect",
          "How do we know the binary in production is the one built from reviewed source?",
          r"pinned|sbom|signed build|reproducible", _supply),
    Check("TESTS", "Threat model and fuzzing", "medium", "Security architect",
          "Where is the threat model and what has been fuzzed?", r"threat model|fuzz", _tests),
    Check("INCIDENT", "Compromise runbook, revocation under an hour", "medium", "SRE lead",
          "How long from 'key may be compromised' to 'key revoked', measured in a drill?",
          r"runbook|on-?call|revoke", _incident),
]
BY_ID = {c.id: c for c in CHECKS}
MAX_SCORE = sum(WEIGHT[c.severity] for c in CHECKS)


def verdict_for(failed: list[str]) -> str:
    sev = [BY_ID[i].severity for i in failed]
    if "critical" in sev or sev.count("high") >= 3:
        return "HOLD"
    return "SHIP WITH CONDITIONS" if failed else "SHIP"
