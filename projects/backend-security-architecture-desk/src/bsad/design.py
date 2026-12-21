"""Security review of a backend design brief. Each check reads one design fact and names the secure pattern
and the question to ask the author. A fact set to "n/a" is not part of that design and is skipped."""

from dataclasses import dataclass

SEV = {"critical": 3, "high": 2, "medium": 1}


def _in(*allowed):
    return lambda v: v in allowed


def _list_has(*need):
    return lambda v: isinstance(v, list) and set(need) <= set(v)


@dataclass(frozen=True)
class Check:
    id: str
    title: str
    severity: str
    fact: str
    ok: object
    pattern: str
    question: str


CHECKS = [
    Check("threat_model", "Threat model reviewed before build", "critical", "threat_model",
          lambda v: v is True,
          "A dated threat model linked from the design ticket, with every accepted risk owned and signed.",
          "Where is the threat model, and which risks are accepted rather than fixed?"),
    Check("caller_auth", "Every caller proves who it is", "critical", "caller_auth",
          _in("mtls", "oidc-mfa"),
          "mTLS between services; OIDC with MFA for staff; short-lived tokens bound to one audience.",
          "Who calls this service and how does it prove its identity?"),
    Check("authz", "Authorization checks the object, not only the role", "critical", "authz",
          _in("per-object"),
          "Every query scoped to the caller's account; object-level tests cover cross-account access.",
          "How do you stop account A reading or moving account B's wallet?"),
    Check("key_custody", "Signing keys stay in HSM/KMS and never export", "critical", "key_custody",
          _in("hsm-kms-nonexportable"),
          "Generate and use keys in HSM/KMS; no plaintext export; operator and approver are different roles.",
          "Where does the private key live, and who can export it?"),
    Check("signing_policy", "Signing checks chain id, nonce, amount limits and dual approval", "critical", "signing_policy",
          _list_has("chain-id", "nonce", "amount-limits", "dual-approval"),
          "Policy runs before the key is used; high-value withdrawals need two named approvers.",
          "What stops a replayed or over-limit withdrawal from being signed?"),
    Check("rotation_days", "Keys and secrets rotate within 90 days", "high", "rotation_days",
          lambda v: isinstance(v, int) and 0 < v <= 90,
          "KMS/HSM key rotation with an overlap window; short-lived vault credentials for services.",
          "How old is the oldest key or secret this service uses?"),
    Check("field_protection", "Account and identity fields are encrypted or tokenised at field level", "high", "field_protection",
          _in("field-encrypted", "tokenised"),
          "Application-level envelope encryption with a per-tenant data key, or tokenisation for account numbers.",
          "Which fields are sensitive, and what protects them in a database dump or backup?"),
    Check("transport", "Traffic is TLS and internal calls use mTLS", "high", "transport",
          _in("tls13-mtls", "tls12-mtls"),
          "TLS 1.2+ at the edge, mTLS between tiers, no cleartext internal calls.",
          "Which internal calls are not mutual TLS?"),
    Check("db_access", "Database access is parameterised with a least-privilege role", "critical", "db_access",
          _in("parameterised+least-privilege", "orm+least-privilege"),
          "Parameterised queries or a query builder; the service role can touch only its own schema.",
          "What SQL does the service build, and what can its database role read?"),
    Check("audit_log", "Sensitive actions land in a hash-chained audit log", "high", "audit_log",
          _in("hash-chained", "append-only-worm"),
          "Append-only, hash-chained log of who approved or signed what, shipped off-host with alerting.",
          "Which actions are audited, and where is the log anchored?"),
    Check("secrets_source", "Secrets come from a vault as short-lived credentials", "critical", "secrets_source",
          _in("vault-shortlived"),
          "Vault-issued short-lived credentials or workload identity; no secrets in env vars or the repository.",
          "Where do the service's database password and API keys come from?"),
    Check("outbound", "Outbound calls go through an allow-list", "high", "outbound",
          _in("allowlist", "none"),
          "Allow-list partner and RPC hosts; block cloud metadata and private ranges before connecting.",
          "What stops this service calling an internal admin endpoint or cloud metadata?"),
    Check("webhook_signing", "Partner webhooks are signed with a timestamp and replay window", "high", "webhook_signing",
          _in("hmac+timestamp+rotation"),
          "HMAC-SHA256 over body and timestamp, 5-minute replay window, one secret per partner rotated on schedule.",
          "How does a partner tell a real event from a forged or replayed one?"),
    Check("ci_scans", "Pipeline runs dependency, secret and IaC scanning", "high", "ci_scans",
          _list_has("sca", "secret-scan"),
          "CI runs SCA, secret scanning and SAST; images pinned by digest; cloud access through OIDC.",
          "Which scan blocks a merge when it fails?"),
    Check("restore_tested", "Encrypted backups and a rehearsed restore", "medium", "restore_tested",
          lambda v: v is True,
          "Encrypted backups, a restore test on a schedule and ledger reconciliation after restore.",
          "When was the last restore test, and how long did it take?"),
    Check("logs_redact", "Logs and traces redact keys, tokens and account data", "high", "logs_redact",
          lambda v: v is True,
          "Structured logging with a field allow-list; never log secrets, private keys or raw account numbers.",
          "What shows up in the log line for a failed signing call?"),
]

SAMPLES = {
    "withdrawal_v2": {
        "label": "Withdrawal approvals v2: key and auth gaps",
        "summary": "New service that decides which withdrawal requests are auto-approved and which go to a second "
                   "approver; it signs each approval and keeps the decision record in Postgres.",
        "facts": {
            "threat_model": False,
            "caller_auth": "mtls",
            "authz": "role-only",
            "key_custody": "env-var",
            "signing_policy": ["amount-limits", "dual-approval"],
            "rotation_days": 180,
            "field_protection": "disk-only",
            "transport": "tls12-mtls",
            "db_access": "parameterised+least-privilege",
            "audit_log": "application-log",
            "secrets_source": "environment",
            "outbound": "none",
            "webhook_signing": "n/a",
            "ci_scans": ["sast", "sca"],
            "restore_tested": True,
            "logs_redact": False,
        },
    },
    "indexer_v2": {
        "label": "Deposit indexer v2: sound, one restore gap",
        "summary": "Rewrite of the deposit indexer that reads chain nodes, writes the ledger index and hands events "
                   "to the webhook dispatcher.",
        "facts": {
            "threat_model": True,
            "caller_auth": "mtls",
            "authz": "per-object",
            "key_custody": "n/a",
            "signing_policy": "n/a",
            "rotation_days": 60,
            "field_protection": "tokenised",
            "transport": "tls13-mtls",
            "db_access": "parameterised+least-privilege",
            "audit_log": "hash-chained",
            "secrets_source": "vault-shortlived",
            "outbound": "allowlist",
            "webhook_signing": "n/a",
            "ci_scans": ["sast", "sca", "secret-scan"],
            "restore_tested": False,
            "logs_redact": True,
        },
    },
    "webhook_hardened": {
        "label": "Partner webhook dispatcher: after the fixes",
        "summary": "Existing dispatcher after the review: signed events to allow-listed partner URLs, field-encrypted "
                   "secrets and a rehearsed restore.",
        "facts": {
            "threat_model": True,
            "caller_auth": "mtls",
            "authz": "per-object",
            "key_custody": "n/a",
            "signing_policy": "n/a",
            "rotation_days": 90,
            "field_protection": "field-encrypted",
            "transport": "tls13-mtls",
            "db_access": "parameterised+least-privilege",
            "audit_log": "hash-chained",
            "secrets_source": "vault-shortlived",
            "outbound": "allowlist",
            "webhook_signing": "hmac+timestamp+rotation",
            "ci_scans": ["sast", "sca", "secret-scan"],
            "restore_tested": True,
            "logs_redact": True,
        },
    },
}


def review(facts: dict) -> dict:
    findings = []
    lost = 0
    total = 0
    ran = 0
    skipped = 0
    for c in CHECKS:
        value = facts.get(c.fact)
        if value == "n/a":
            skipped += 1
            continue
        ran += 1
        total += SEV[c.severity]
        if not c.ok(value):
            findings.append({
                "id": c.id, "title": c.title, "severity": c.severity,
                "read": f"{c.fact} = {value!r}", "pattern": c.pattern, "question": c.question,
            })
            lost += SEV[c.severity]
    score = round(100 * (total - lost) / total) if total else 100
    crit = sum(f["severity"] == "critical" for f in findings)
    high = sum(f["severity"] == "high" for f in findings)
    if crit or high >= 3:
        verdict = "HOLD"
    elif findings:
        verdict = "SHIP WITH CONDITIONS"
    else:
        verdict = "SHIP"
    return {
        "score": score, "verdict": verdict, "findings": findings, "checks_run": ran, "checks_skipped": skipped,
        "decision": decision(verdict, findings),
    }


def decision(verdict: str, findings: list) -> str:
    if not findings:
        return "Decision: ship. No open findings."
    first = sorted(findings, key=lambda f: -SEV[f["severity"]])[:3]
    lines = "; ".join(f"{f['title'].lower()} ({f['severity']})" for f in first)
    if verdict == "HOLD":
        return f"Decision: hold. Close before launch: {lines}. Speed is not traded against these."
    return f"Decision: ship behind a flag. Conditions, owner and date required for: {lines}."
