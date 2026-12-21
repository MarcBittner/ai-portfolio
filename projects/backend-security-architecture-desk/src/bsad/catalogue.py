"""Controls, threats, services and data flows for a synthetic digital-asset platform.

Framework references are a starter mapping for a design review conversation, not an audit result.
"""

CONTROLS = {
    "authz_object_level": {
        "name": "Object-level authorization on wallet and transaction records",
        "nist": "AC-3", "cis": "6.8", "ccm": "IAM-05", "iso": "A.8.3",
        "proof": "Test that account A cannot read or move account B's wallet through every endpoint.",
    },
    "encryption": {
        "name": "Encryption in transit and at rest",
        "nist": "SC-8, SC-28", "cis": "3.10, 3.11", "ccm": "CEK-03", "iso": "A.8.24",
        "proof": "TLS configuration scan plus storage encryption setting exported from the cloud account.",
    },
    "field_protection": {
        "name": "Field-level encryption or tokenisation for account and identity data",
        "nist": "SC-28, MP-5", "cis": "3.11", "ccm": "CEK-03", "iso": "A.8.24",
        "proof": "Database dump or backup shows ciphertext or tokens for the sensitive columns; keys live in KMS/HSM.",
    },
    "key_custody": {
        "name": "Non-exportable key custody in HSM/KMS with rotation and separation of duties",
        "nist": "SC-12, SC-13, IA-5", "cis": "3.11", "ccm": "CEK-04", "iso": "A.8.24",
        "proof": "Key policy shows no plaintext export, operator and approver are separate roles, rotation date recorded.",
    },
    "signing_policy": {
        "name": "Transaction signing policy on chain id, nonce, amount limits, allowlist and dual approval",
        "nist": "AC-3, SI-10", "cis": "6.8", "ccm": "IVS-04", "iso": "A.8.3",
        "proof": "Policy tests show a replay, a wrong chain id, an over-limit amount or a single-approver withdrawal is refused.",
    },
    "param_queries": {
        "name": "Parameterised queries and server-side input validation",
        "nist": "SI-10", "cis": "16.12", "ccm": "AIS-04", "iso": "A.8.28",
        "proof": "SAST rule for string-built queries is clean; negative tests for injection payloads pass.",
    },
    "threat_model": {
        "name": "Threat model reviewed before build",
        "nist": "SA-8", "cis": "16.14", "ccm": "AIS-04", "iso": "A.8.27",
        "proof": "A dated threat model in the repository, linked from the design ticket, with open items owned.",
    },
    "cis_baseline": {
        "name": "Cloud configuration baseline (CIS benchmark) with drift checks",
        "nist": "CM-6", "cis": "4.1", "ccm": "IVS-04", "iso": "A.8.9",
        "proof": "Benchmark scan report for the account, with exceptions listed.",
    },
    "sca_in_ci": {
        "name": "Dependency and image scanning in the pipeline, with a fix deadline",
        "nist": "RA-5, SI-2", "cis": "16.4", "ccm": "TVM-05", "iso": "A.8.8",
        "proof": "Pipeline run showing the scan, and the policy that fails the build above an agreed severity.",
    },
    "sso_mfa": {
        "name": "Strong sign-in: SSO with MFA or short-lived tokens bound to one audience",
        "nist": "IA-2, IA-5", "cis": "6.3", "ccm": "IAM-14", "iso": "A.8.5",
        "proof": "Identity provider policy export showing MFA required; token lifetime and audience checked.",
    },
    "pinned_pipeline": {
        "name": "Pinned pipeline actions, least-privilege tokens, no long-lived cloud keys",
        "nist": "SR-3, SI-7", "cis": "16.5", "ccm": "AIS-06", "iso": "A.5.21",
        "proof": "Workflow review is clean; cloud login uses short-lived federation.",
    },
    "central_logging": {
        "name": "Central security logging with alerting",
        "nist": "AU-2, SI-4", "cis": "8.2", "ccm": "LOG-03", "iso": "A.8.15",
        "proof": "A sign-in failure and an authorization failure both appear in the central log within a minute.",
    },
    "audit_chain": {
        "name": "Hash-chained audit log for sensitive actions",
        "nist": "AU-9, AU-10", "cis": "8.5", "ccm": "LOG-05", "iso": "A.8.15",
        "proof": "Audit entries are append-only and hash-chained off-host; verification fails after any edit.",
    },
    "egress_allowlist": {
        "name": "Outbound allow-list for webhooks, RPC and any URL fetch",
        "nist": "SC-7", "cis": "13.4", "ccm": "IVS-03", "iso": "A.8.22",
        "proof": "Request to a cloud metadata address and to a private range is refused in a test.",
    },
    "webhook_signing": {
        "name": "HMAC-signed webhooks with timestamp, replay window and secret rotation",
        "nist": "SC-12, SC-13, SI-7", "cis": "3.11", "ccm": "CEK-04", "iso": "A.8.24",
        "proof": "Partner verifies an HMAC-SHA256 signature over body and timestamp; a replayed or edited event is refused.",
    },
    "rate_limit_waf": {
        "name": "Rate limiting and a web application firewall at the edge",
        "nist": "SC-5", "cis": "13.10", "ccm": "IVS-03", "iso": "A.8.20",
        "proof": "Burst test shows throttling; WAF rules in blocking mode, not detect-only.",
    },
    "secrets_vault": {
        "name": "Secrets in a vault with scanning of code, environment and logs",
        "nist": "IA-5, SC-12", "cis": "3.11", "ccm": "CEK-04", "iso": "A.5.17",
        "proof": "Secret scanner on every push; no credential in repository history; rotation date recorded.",
    },
    "segmentation": {
        "name": "Trust-zone segmentation; the key zone accepts mTLS from named callers only",
        "nist": "SC-7", "cis": "12.2", "ccm": "IVS-03", "iso": "A.8.22",
        "proof": "Network policy matches the trust-zone diagram; the key zone refuses every other caller.",
    },
    "backup_restore": {
        "name": "Encrypted backups with a rehearsed restore and ledger reconciliation",
        "nist": "CP-9, CP-10", "cis": "11.2", "ccm": "BCR-08", "iso": "A.8.13",
        "proof": "Restore test report with restore time, plus a reconciliation run that shows no missing ledger entry.",
    },
}

DATA_IMPACT = {"public": 1, "internal": 2, "confidential": 4, "regulated": 5}

THREATS = [
    {"id": "TH-01", "title": "A customer reads or moves another customer's wallet records", "stride": "Elevation of privilege",
     "owasp": "A01 Broken Access Control", "control": "authz_object_level", "likelihood": 3,
     "when": lambda a: a["multi_user"]},
    {"id": "TH-02", "title": "Signing keys are copied or exported from the custody boundary", "stride": "Information disclosure",
     "owasp": "A02 Cryptographic Failures", "control": "key_custody", "likelihood": 2,
     "when": lambda a: a["holds_keys"]},
    {"id": "TH-03", "title": "A withdrawal is signed without policy checks or replayed on another chain", "stride": "Tampering",
     "owasp": "A04 Insecure Design", "control": "signing_policy", "likelihood": 3,
     "when": lambda a: a["requests_signing"] or a["holds_keys"]},
    {"id": "TH-04", "title": "Injection through user-, partner- or chain-controlled input", "stride": "Tampering",
     "owasp": "A03 Injection", "control": "param_queries", "likelihood": 3,
     "when": lambda a: a["has_db"]},
    {"id": "TH-05", "title": "A design flaw in a new service reaches production unreviewed", "stride": "All",
     "owasp": "A04 Insecure Design", "control": "threat_model", "likelihood": 3,
     "when": lambda a: a["in_design"]},
    {"id": "TH-06", "title": "A cloud resource is left in an unsafe default configuration", "stride": "Information disclosure",
     "owasp": "A05 Security Misconfiguration", "control": "cis_baseline", "likelihood": 3,
     "when": lambda a: True},
    {"id": "TH-07", "title": "A known-vulnerable dependency ships to production", "stride": "Tampering",
     "owasp": "A06 Vulnerable and Outdated Components", "control": "sca_in_ci", "likelihood": 4,
     "when": lambda a: a["ci"]},
    {"id": "TH-08", "title": "Account takeover through a stolen or weakly bound session token", "stride": "Spoofing",
     "owasp": "A07 Identification and Authentication Failures", "control": "sso_mfa", "likelihood": 3,
     "when": lambda a: a["auth"] in ("password", "api-key", "oauth-token")},
    {"id": "TH-09", "title": "A poisoned pipeline or third-party action deploys code", "stride": "Tampering",
     "owasp": "A08 Software and Data Integrity Failures", "control": "pinned_pipeline", "likelihood": 3,
     "when": lambda a: a["ci"]},
    {"id": "TH-10", "title": "A sensitive action leaves no trace to investigate", "stride": "Repudiation",
     "owasp": "A09 Security Logging and Monitoring Failures", "control": "central_logging", "likelihood": 3,
     "when": lambda a: True},
    {"id": "TH-11", "title": "The server fetches an attacker-chosen URL or RPC endpoint", "stride": "Information disclosure",
     "owasp": "A10 Server-Side Request Forgery", "control": "egress_allowlist", "likelihood": 3,
     "when": lambda a: a["fetches_urls"]},
    {"id": "TH-12", "title": "The service is knocked offline by a request flood", "stride": "Denial of service",
     "owasp": "A04 Insecure Design", "control": "rate_limit_waf", "likelihood": 3,
     "when": lambda a: a["internet"]},
    {"id": "TH-13", "title": "A secret or key is exposed in source, environment variables or logs", "stride": "Information disclosure",
     "owasp": "CICD-SEC-6 Insufficient Credential Hygiene", "control": "secrets_vault", "likelihood": 3,
     "when": lambda a: True},
    {"id": "TH-14", "title": "One compromised service reaches the signing or ledger tier", "stride": "Elevation of privilege",
     "owasp": "A05 Security Misconfiguration", "control": "segmentation", "likelihood": 2,
     "when": lambda a: a["internal_services"]},
    {"id": "TH-15", "title": "Ledger or transaction records are altered without detection", "stride": "Tampering",
     "owasp": "A08 Software and Data Integrity Failures", "control": "audit_chain", "likelihood": 2,
     "when": lambda a: a["has_db"]},
    {"id": "TH-16", "title": "Sensitive account or identity fields are readable in a database, backup or log", "stride": "Information disclosure",
     "owasp": "A02 Cryptographic Failures", "control": "field_protection", "likelihood": 3,
     "when": lambda a: a["has_db"] and a["data"] in ("confidential", "regulated")},
    {"id": "TH-17", "title": "A partner webhook is forged or replayed", "stride": "Spoofing",
     "owasp": "A08 Software and Data Integrity Failures", "control": "webhook_signing", "likelihood": 3,
     "when": lambda a: a["webhooks"]},
    {"id": "TH-18", "title": "Ledger data cannot be restored after a bad deploy or a lost database", "stride": "Denial of service",
     "owasp": "A04 Insecure Design", "control": "backup_restore", "likelihood": 2,
     "when": lambda a: a["has_db"]},
]

APPS = [
    {"id": "withdrawal-api", "name": "Withdrawal API", "kind": "api", "owner": "Payments Platform", "cloud": "AWS",
     "zone": "edge", "data": "regulated", "internet": True, "auth": "oauth-token", "multi_user": True, "has_db": True,
     "holds_keys": False, "requests_signing": True, "fetches_urls": False, "webhooks": False, "ci": True, "in_design": False,
     "internal_services": True, "criticality": 5,
     "controls": ["encryption", "authz_object_level", "param_queries", "central_logging", "rate_limit_waf", "cis_baseline",
                  "sca_in_ci", "secrets_vault"],
     "blurb": "Customer and partner REST API for balances, addresses and withdrawal requests. Keeps wallet records in Postgres "
              "and asks the signing service to authorise transfers. Session tokens carry no second factor."},
    {"id": "signing-service", "name": "Signing service", "kind": "service", "owner": "Custody Engineering", "cloud": "AWS",
     "zone": "key", "data": "regulated", "internet": False, "auth": "mtls", "multi_user": False, "has_db": False,
     "holds_keys": True, "requests_signing": False, "fetches_urls": False, "webhooks": False, "ci": True, "in_design": False,
     "internal_services": True, "criticality": 5,
     "controls": ["key_custody", "signing_policy", "encryption", "central_logging", "audit_chain", "segmentation",
                  "secrets_vault", "cis_baseline"],
     "blurb": "Custody signing service behind HSM/KMS. Signs a withdrawal only after policy checks; accepts mTLS from named "
              "callers and hash-chains every decision. Its build does not scan dependencies or pin pipeline actions yet."},
    {"id": "chain-indexer", "name": "Chain indexer", "kind": "service", "owner": "Ledger Engineering", "cloud": "AWS",
     "zone": "service", "data": "confidential", "internet": False, "auth": "mtls", "multi_user": False, "has_db": True,
     "holds_keys": False, "requests_signing": False, "fetches_urls": True, "webhooks": False, "ci": True, "in_design": False,
     "internal_services": True, "criticality": 4,
     "controls": ["param_queries", "encryption", "central_logging", "segmentation", "cis_baseline", "sca_in_ci"],
     "blurb": "Reads blocks and transactions from chain nodes and RPC providers, then writes the ledger index. Untrusted "
              "chain data crosses the trust boundary here."},
    {"id": "deposit-watcher", "name": "Deposit watcher", "kind": "service", "owner": "Ledger Engineering", "cloud": "AWS",
     "zone": "service", "data": "confidential", "internet": False, "auth": "mtls", "multi_user": False, "has_db": True,
     "holds_keys": False, "requests_signing": False, "fetches_urls": False, "webhooks": True, "ci": True, "in_design": True,
     "internal_services": True, "criticality": 4,
     "controls": ["encryption", "central_logging"],
     "blurb": "Confirms incoming deposits, updates balances and emits signed events to partners. Version 2 is in design "
              "review; only the base encryption and logging baseline is in place."},
    {"id": "partner-webhook-dispatcher", "name": "Partner webhook dispatcher", "kind": "service", "owner": "Integrations",
     "cloud": "AWS", "zone": "edge", "data": "confidential", "internet": False, "auth": "api-key", "multi_user": False,
     "has_db": True, "holds_keys": False, "requests_signing": False, "fetches_urls": True, "webhooks": True, "ci": True,
     "in_design": False, "internal_services": True, "criticality": 3,
     "controls": ["encryption", "central_logging", "cis_baseline", "param_queries", "sca_in_ci", "secrets_vault", "audit_chain"],
     "blurb": "Sends deposit and withdrawal events to partner callback URLs with HMAC signatures. Stores partner endpoints "
              "and signing secrets in Postgres."},
    {"id": "analytics-export", "name": "Analytics export", "kind": "pipeline", "owner": "Data Platform", "cloud": "Google Cloud",
     "zone": "data", "data": "regulated", "internet": False, "auth": "sso-oidc", "multi_user": True, "has_db": True,
     "holds_keys": False, "requests_signing": False, "fetches_urls": False, "webhooks": False, "ci": True, "in_design": False,
     "internal_services": True, "criticality": 3,
     "controls": ["sso_mfa", "encryption", "cis_baseline", "central_logging", "param_queries", "audit_chain",
                  "backup_restore", "sca_in_ci", "authz_object_level"],
     "blurb": "Nightly export of ledger and customer records to the analytics warehouse. Staff run it behind single sign-on; "
              "bulk copies of regulated data leave the ledger zone."},
]
BY_APP = {a["id"]: a for a in APPS}
BY_THREAT = {t["id"]: t for t in THREATS}

ZONES = [
    {"id": "external", "name": "External", "note": "Customers, partners and chain networks",
     "systems": ["Customer and partner apps", "Partner callback URLs", "Chain nodes / RPC providers"]},
    {"id": "edge", "name": "Edge zone", "note": "Internet-facing and outbound entry points", "systems": []},
    {"id": "service", "name": "Service zone", "note": "Internal backend services, mTLS between tiers", "systems": []},
    {"id": "key", "name": "Key zone", "note": "HSM/KMS boundary; named mTLS callers only", "systems": ["HSM / KMS"]},
    {"id": "data", "name": "Data zone", "note": "Ledger, analytics and warehouse", "systems": ["Ledger Postgres", "Analytics warehouse"]},
]

FLOWS = [
    {"from": "Customer and partner apps", "to": "Withdrawal API", "protocol": "HTTPS, OAuth bearer token", "data": "regulated",
     "note": "Withdrawal requests, balances and addresses"},
    {"from": "Withdrawal API", "to": "Signing service", "protocol": "mTLS, signing request", "data": "regulated",
     "note": "Chain id, nonce, amount, destination, approvals"},
    {"from": "Signing service", "to": "HSM / KMS", "protocol": "PKCS#11 / KMS, key never exported", "data": "regulated",
     "note": "Signature over the transaction digest"},
    {"from": "Withdrawal API", "to": "Ledger Postgres", "protocol": "TLS, parameterised SQL", "data": "regulated",
     "note": "Wallet, balance and request records"},
    {"from": "Chain nodes / RPC providers", "to": "Chain indexer", "protocol": "HTTPS, untrusted chain data", "data": "confidential",
     "note": "Blocks, transactions, reorg notices"},
    {"from": "Chain indexer", "to": "Ledger Postgres", "protocol": "TLS, parameterised writes", "data": "confidential",
     "note": "Ledger index entries"},
    {"from": "Deposit watcher", "to": "Partner webhook dispatcher", "protocol": "internal queue, signed events", "data": "confidential",
     "note": "Deposit and withdrawal events"},
    {"from": "Partner webhook dispatcher", "to": "Partner callback URLs", "protocol": "HTTPS, HMAC-SHA256 signature", "data": "confidential",
     "note": "Events with timestamp and replay window"},
    {"from": "Staff SSO", "to": "Analytics export", "protocol": "OIDC with MFA", "data": "regulated",
     "note": "Export run approvals and queries"},
    {"from": "Analytics export", "to": "Analytics warehouse", "protocol": "nightly bulk copy, encrypted", "data": "regulated",
     "note": "Ledger and customer records for reporting"},
]
