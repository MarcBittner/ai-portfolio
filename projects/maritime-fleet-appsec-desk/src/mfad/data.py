"""Synthetic maritime fleet platform: services, trust zones, data flows, threat rules and design samples.
Every name, count and value is fictional."""

from __future__ import annotations

from typing import Any

SLA_DAYS = {"Critical": 30, "High": 30, "Medium": 90, "Low": 180}
REQUIRED_SCANS = ("sast", "secrets", "sca", "dast")
RATING_BANDS = [(20, "Critical"), (12, "High"), (6, "Medium"), (0, "Low")]

ZONES = [
    {"id": "edge", "name": "Vessel edge", "note": "Onboard compute with intermittent satellite links; store-and-forward."},
    {"id": "uplink", "name": "Uplink DMZ", "note": "Internet-adjacent ingress for vessel links; no direct cloud trust."},
    {"id": "cloud", "name": "Cloud services", "note": "Operator and vessel-facing APIs on managed cloud infrastructure."},
    {"id": "operator", "name": "Operator access", "note": "Staff and customer web console; single sign-on."},
    {"id": "data", "name": "Data tier", "note": "Batch ingestion and analytics; stores AIS and sensor history."},
    {"id": "build", "name": "Build and supply chain", "note": "Shared pipeline, artifact registry and device identity CA.",
     "systems": ["CI/CD", "Artifact registry", "Device identity CA"]},
]

FLOWS = [
    {"from": "Vessel edge agent", "to": "Satellite uplink gateway", "protocol": "mTLS over satellite link",
     "data": "Telemetry batches, position", "note": "Crosses the vessel boundary; store-and-forward."},
    {"from": "Satellite uplink gateway", "to": "Telemetry ingest API", "protocol": "HTTPS, service identity",
     "data": "Telemetry JSON", "note": "Validated at the cloud edge."},
    {"from": "Telemetry ingest API", "to": "AIS data pipeline", "protocol": "Queue and object store",
     "data": "Telemetry events", "note": "At-least-once delivery."},
    {"from": "Operator console", "to": "Fleet command API", "protocol": "HTTPS, OIDC bearer",
     "data": "Command requests", "note": "From the operator network over the internet."},
    {"from": "Fleet command API", "to": "Satellite uplink gateway", "protocol": "mTLS",
     "data": "Signed vessel commands", "note": "Queued for downlink."},
    {"from": "Satellite uplink gateway", "to": "Vessel edge agent", "protocol": "Satellite downlink",
     "data": "Signed commands", "note": "Reaches a device that acts on it."},
    {"from": "Operator console", "to": "Voyage planning API", "protocol": "HTTPS, OIDC bearer",
     "data": "Voyage plans, schedules", "note": "Web UI to API."},
    {"from": "Voyage planning API", "to": "Cloud data store", "protocol": "SQL",
     "data": "Voyages, vessel ownership", "note": "Same VPC."},
    {"from": "AIS data pipeline", "to": "Cloud data store", "protocol": "Batch SQL",
     "data": "AIS history, sensor events", "note": "Shared analyst role."},
    {"from": "CI/CD", "to": "Artifact registry and cloud runtime", "protocol": "Build and deploy",
     "data": "Images, manifests", "note": "Signed commits; mutable tags still allowed."},
    {"from": "Device identity CA", "to": "Vessel edge agent", "protocol": "Certificate issuance",
     "data": "Device certificate", "note": "Trust root for vessel mTLS."},
]

# Each rule applies to the shape of a service and is covered only when its control fact is in place.
THREAT_RULES: list[dict[str, Any]] = [
    {
        "id": "TM-01", "title": "Caller authentication", "stride": "Spoofing",
        "owasp": "API2:2023 Broken Authentication", "cwe": "CWE-306", "likelihood": 4, "impact": 5,
        "applies": lambda s: True,
        "covered": lambda s: s["facts"]["auth"] in ("mtls", "oidc", "service"),
        "proof": lambda s: f"Caller identity is {s['facts']['auth']}.",
        "control": "mTLS between vessels and the uplink; OIDC with MFA for staff; short-lived audience-bound tokens.",
    },
    {
        "id": "TM-02", "title": "Object-level authorization", "stride": "Elevation of Privilege",
        "owasp": "API1:2023 Broken Object Level Authorization", "cwe": "CWE-639", "likelihood": 4, "impact": 4,
        "applies": lambda s: True,
        "covered": lambda s: s["facts"]["object_authz"] == "owner-check",
        "proof": lambda s: f"Requests name a vessel or voyage; authorization is {s['facts']['object_authz']}.",
        "control": "Scope every read and write to the caller's fleet; cross-fleet object tests run in CI.",
    },
    {
        "id": "TM-03", "title": "Token validation", "stride": "Spoofing",
        "owasp": "API2:2023 Broken Authentication", "cwe": "CWE-347", "likelihood": 3, "impact": 5,
        "applies": lambda s: s["facts"]["token_validation"] != "n/a",
        "covered": lambda s: s["facts"]["token_validation"] == "pinned",
        "proof": lambda s: f"Session token validation is {s['facts']['token_validation']}.",
        "control": "Pin the accepted algorithm and issuer; reject unsigned or alg-none tokens; verify audience.",
    },
    {
        "id": "TM-04", "title": "Transport encryption", "stride": "Information Disclosure",
        "owasp": "API8:2023 Security Misconfiguration", "cwe": "CWE-319", "likelihood": 3, "impact": 4,
        "applies": lambda s: True,
        "covered": lambda s: s["facts"]["transport"] in ("tls", "mtls"),
        "proof": lambda s: f"Link transport is {s['facts']['transport']}.",
        "control": "TLS 1.2+ on every link; mTLS between vessel, uplink and cloud tiers; certificate pinning on the edge.",
    },
    {
        "id": "TM-05", "title": "Secret handling", "stride": "Information Disclosure",
        "owasp": "A04:2021 Insecure Design", "cwe": "CWE-798", "likelihood": 3, "impact": 4,
        "applies": lambda s: True,
        "covered": lambda s: s["facts"]["secrets_source"] in ("kms", "vault"),
        "proof": lambda s: f"Secrets are loaded from {s['facts']['secrets_source']}.",
        "control": "Secrets in a managed vault or KMS, short-lived, rotated within 90 days; no literals in source or env files.",
    },
    {
        "id": "TM-06", "title": "Vessel command replay or forgery", "stride": "Tampering",
        "owasp": "API10:2023 Unsafe Consumption of APIs", "cwe": "CWE-294", "likelihood": 4, "impact": 5,
        "applies": lambda s: bool(s.get("command_channel")),
        "covered": lambda s: s["facts"]["command_signing"] == "nonce-expiry-sig",
        "proof": lambda s: f"Command signing mode is {s['facts']['command_signing']}.",
        "control": "Sign commands with a per-vessel key; include a nonce, expiry and sequence; reject replays at the edge agent.",
    },
    {
        "id": "TM-07", "title": "Injection from untrusted telemetry or command input", "stride": "Tampering",
        "owasp": "A03:2021 Injection", "cwe": "CWE-20", "likelihood": 4, "impact": 4,
        "applies": lambda s: True,
        "covered": lambda s: s["facts"]["input_handling"] == "validated",
        "proof": lambda s: f"Inbound payloads are {s['facts']['input_handling']} before reaching parsers and queries.",
        "control": "Schema validation at the boundary; parameterised queries; allowlisted arguments; never deserialise untrusted blobs.",
    },
    {
        "id": "TM-08", "title": "Sensitive data at rest unprotected", "stride": "Information Disclosure",
        "owasp": "A02:2021 Cryptographic Failures", "cwe": "CWE-311", "likelihood": 3, "impact": 4,
        "applies": lambda s: bool(s.get("stores_sensitive")),
        "covered": lambda s: s["facts"]["field_protection"] == "encrypted-at-rest",
        "proof": lambda s: f"Stored records are {s['facts']['field_protection']}.",
        "control": "Envelope encryption with a per-fleet data key for vessel and voyage fields; no plaintext in backups or exports.",
    },
    {
        "id": "TM-09", "title": "Server-side request forgery from outbound fetches", "stride": "Information Disclosure",
        "owasp": "API7:2023 Server Side Request Forgery", "cwe": "CWE-918", "likelihood": 3, "impact": 4,
        "applies": lambda s: bool(s.get("outbound_fetch")),
        "covered": lambda s: bool(s["facts"]["egress_allowlist"]),
        "proof": lambda s: "Outbound fetches use an allowlist." if s["facts"]["egress_allowlist"]
        else "Outbound fetches accept any URL without an allowlist.",
        "control": "Allowlisted outbound hosts and paths; block link-local and metadata addresses at the network layer.",
    },
    {
        "id": "TM-10", "title": "Missing rate limits on auth and command endpoints", "stride": "Denial of Service",
        "owasp": "API4:2023 Unrestricted Resource Consumption", "cwe": "CWE-770", "likelihood": 3, "impact": 3,
        "applies": lambda s: bool(s.get("internet_facing")) or bool(s.get("command_channel")),
        "covered": lambda s: bool(s["facts"]["rate_limit"]),
        "proof": lambda s: "Rate limits are enforced per caller." if s["facts"]["rate_limit"]
        else "No per-caller rate limit is configured.",
        "control": "Per-caller and per-vessel quotas; exponential backoff on failed authentication and command submissions.",
    },
    {
        "id": "TM-11", "title": "Credentials or tokens written to logs", "stride": "Information Disclosure",
        "owasp": "A09:2021 Security Logging and Monitoring Failures", "cwe": "CWE-532", "likelihood": 3, "impact": 3,
        "applies": lambda s: True,
        "covered": lambda s: bool(s["facts"]["log_redaction"]),
        "proof": lambda s: "Logs redact authorization headers and tokens." if s["facts"]["log_redaction"]
        else "Logs do not redact authorization headers or tokens.",
        "control": "Structured logging with a redaction filter for Authorization, cookie and token fields; log review alerts on secrets.",
    },
    {
        "id": "TM-12", "title": "Debug or admin surface exposed", "stride": "Information Disclosure",
        "owasp": "A05:2021 Security Misconfiguration", "cwe": "CWE-489", "likelihood": 3, "impact": 4,
        "applies": lambda s: True,
        "covered": lambda s: not s["facts"]["debug_endpoints"],
        "proof": lambda s: "No debug or admin route is exposed." if not s["facts"]["debug_endpoints"]
        else "A debug route is reachable in the deployed build.",
        "control": "Strip debug routes from production builds; gate admin routes behind SSO and network policy.",
    },
    {
        "id": "TM-13", "title": "Unsigned or unpinned build artifacts", "stride": "Tampering",
        "owasp": "A08:2021 Software and Data Integrity Failures", "cwe": "CWE-494", "likelihood": 3, "impact": 5,
        "applies": lambda s: True,
        "covered": lambda s: bool(s["facts"]["signed_artifacts"]) and bool(s["facts"]["dependency_pinning"]),
        "proof": lambda s: "Images are signed and dependencies are pinned." if s["facts"]["signed_artifacts"]
        and s["facts"]["dependency_pinning"] else "Artifact signing or dependency pinning is incomplete.",
        "control": "Sign images and provenance attestations; pin dependencies by hash; verify signatures before deploy.",
    },
    {
        "id": "TM-14", "title": "Unsigned edge software update", "stride": "Tampering",
        "owasp": "A08:2021 Software and Data Integrity Failures", "cwe": "CWE-494", "likelihood": 4, "impact": 5,
        "applies": lambda s: bool(s.get("edge")),
        "covered": lambda s: s["facts"]["update_signing"] is True,
        "proof": lambda s: "Edge updates are signed and verified on the device." if s["facts"]["update_signing"]
        else "Edge updates are not signature-verified on the device.",
        "control": "Signed OTA bundles per vessel, verified against a burned-in public key before install; anti-rollback counter.",
    },
    {
        "id": "TM-15", "title": "Weak cryptography", "stride": "Information Disclosure",
        "owasp": "A02:2021 Cryptographic Failures", "cwe": "CWE-327", "likelihood": 2, "impact": 3,
        "applies": lambda s: bool(s.get("uses_crypto")),
        "covered": lambda s: s["facts"]["crypto"] == "modern",
        "proof": lambda s: f"Cryptographic primitives are {s['facts']['crypto']}.",
        "control": "AES-GCM or ChaCha20-Poly1305, SHA-256+, RSA-3072+ or Ed25519; retire MD5, SHA-1 and static IVs.",
    },
    {
        "id": "TM-16", "title": "Default or shared credentials on vessel devices", "stride": "Spoofing",
        "owasp": "A07:2021 Identification and Authentication Failures", "cwe": "CWE-1392", "likelihood": 4, "impact": 4,
        "applies": lambda s: bool(s.get("edge")),
        "covered": lambda s: not s["facts"]["default_creds"],
        "proof": lambda s: "Each device has a unique enrolled identity." if not s["facts"]["default_creds"]
        else "Devices ship with a shared default credential.",
        "control": "Per-device certificates enrolled at manufacture; no shared default login; factory reset rotates the identity.",
    },
    {
        "id": "TM-17", "title": "Missing tamper-evident audit trail", "stride": "Repudiation",
        "owasp": "A09:2021 Security Logging and Monitoring Failures", "cwe": "CWE-778", "likelihood": 2, "impact": 4,
        "applies": lambda s: bool(s.get("audit_required")),
        "covered": lambda s: bool(s["facts"]["audit_log"]),
        "proof": lambda s: "Command and data actions land in an audit log." if s["facts"]["audit_log"]
        else "No audit trail records command and data actions.",
        "control": "Append-only, hash-chained audit log shipped off-host; alert on gaps in sequence.",
    },
    {
        "id": "TM-18", "title": "CI/CD scans missing for this service", "stride": "Tampering",
        "owasp": "A08:2021 Software and Data Integrity Failures", "cwe": "CWE-1104", "likelihood": 3, "impact": 5,
        "applies": lambda s: True,
        "covered": lambda s: set(REQUIRED_SCANS) <= set(s["facts"]["ci_scans"]),
        "proof": lambda s: "Scans in CI: " + (", ".join(s["facts"]["ci_scans"]) or "none") + (
            " (missing " + ", ".join(x for x in REQUIRED_SCANS if x not in s["facts"]["ci_scans"]) + ")"
            if set(REQUIRED_SCANS) - set(s["facts"]["ci_scans"]) else ""),
        "control": "Blocking SAST, secret scanning, SCA and authenticated DAST in the service pipeline, with tuned rules and owners.",
    },
    {
        "id": "TM-19", "title": "Excessive data returned to the operator UI", "stride": "Information Disclosure",
        "owasp": "API3:2023 Broken Object Property Level Authorization", "cwe": "CWE-213", "likelihood": 2, "impact": 3,
        "applies": lambda s: bool(s.get("web")),
        "covered": lambda s: s["facts"]["data_exposure"] == "minimised",
        "proof": lambda s: f"API responses are {s['facts']['data_exposure']}.",
        "control": "Response schemas list only the fields the screen needs; sensitive columns never serialised by default.",
    },
]


def _svc(**kw: Any) -> dict[str, Any]:
    return kw


SERVICES: list[dict[str, Any]] = [
    _svc(
        id="edge-agent", name="Vessel edge agent", zone="Vessel edge",
        data="Position, sensor telemetry, command execution", criticality=5,
        edge=True, satellite=True, command_channel=True, executes_commands=True,
        stores_sensitive=True, outbound_fetch=False, uses_crypto=True, audit_required=True,
        internet_facing=False, web=False,
        facts={
            "auth": "mtls", "token_validation": "n/a", "object_authz": "owner-check", "transport": "mtls",
            "input_handling": "validated", "secrets_source": "vault", "command_signing": "sig-only",
            "field_protection": "encrypted-at-rest", "egress_allowlist": True, "rate_limit": True,
            "log_redaction": True, "audit_log": True, "dependency_pinning": True, "signed_artifacts": True,
            "update_signing": True, "debug_endpoints": False, "default_creds": False, "crypto": "modern",
            "ci_scans": ["sast", "secrets", "sca", "dast"], "data_exposure": "minimised",
        },
        owner="Fleet Platform",
    ),
    _svc(
        id="uplink-gateway", name="Satellite uplink gateway", zone="Uplink DMZ",
        data="Vessel telemetry batches, command relay", criticality=5,
        satellite=True, command_channel=True, stores_sensitive=True, outbound_fetch=True,
        uses_crypto=True, audit_required=True, internet_facing=True, web=False, edge=False,
        facts={
            "auth": "mtls", "token_validation": "n/a", "object_authz": "role-only", "transport": "tls",
            "input_handling": "raw-forwarded", "secrets_source": "env", "command_signing": "sig-only",
            "field_protection": "plaintext", "egress_allowlist": False, "rate_limit": False,
            "log_redaction": False, "audit_log": True, "dependency_pinning": True, "signed_artifacts": False,
            "update_signing": "n/a", "debug_endpoints": True, "default_creds": False, "crypto": "modern",
            "ci_scans": ["sast", "sca"], "data_exposure": "minimised",
        },
        owner="Connectivity",
    ),
    _svc(
        id="telemetry-ingest-api", name="Telemetry ingest API", zone="Cloud services",
        data="Position and sensor telemetry", criticality=4,
        stores_sensitive=True, outbound_fetch=False, uses_crypto=False, audit_required=False,
        internet_facing=True, web=False, edge=False, command_channel=False,
        facts={
            "auth": "oidc", "token_validation": "pinned", "object_authz": "owner-check", "transport": "tls",
            "input_handling": "validated", "secrets_source": "kms", "command_signing": "n/a",
            "field_protection": "encrypted-at-rest", "egress_allowlist": True, "rate_limit": True,
            "log_redaction": True, "audit_log": True, "dependency_pinning": True, "signed_artifacts": True,
            "update_signing": "n/a", "debug_endpoints": False, "default_creds": False, "crypto": "modern",
            "ci_scans": ["sast", "secrets", "sca"], "data_exposure": "minimised",
        },
        owner="Telemetry",
    ),
    _svc(
        id="fleet-command-api", name="Fleet command API", zone="Cloud services",
        data="Vessel commands, operator actions", criticality=5,
        command_channel=True, stores_sensitive=True, outbound_fetch=True, uses_crypto=True,
        audit_required=True, internet_facing=True, web=False, edge=False,
        facts={
            "auth": "oidc", "token_validation": "pinned", "object_authz": "role-only", "transport": "tls",
            "input_handling": "raw-forwarded", "secrets_source": "env", "command_signing": "none",
            "field_protection": "plaintext", "egress_allowlist": False, "rate_limit": False,
            "log_redaction": True, "audit_log": True, "dependency_pinning": True, "signed_artifacts": True,
            "update_signing": "n/a", "debug_endpoints": False, "default_creds": False, "crypto": "modern",
            "ci_scans": ["sast", "sca", "dast"], "data_exposure": "minimised",
        },
        owner="Fleet Command",
    ),
    _svc(
        id="voyage-plan-api", name="Voyage planning API", zone="Cloud services",
        data="Voyage plans, schedules, operator sessions", criticality=3,
        stores_sensitive=True, outbound_fetch=True, uses_crypto=True, audit_required=False,
        internet_facing=True, web=True, edge=False, command_channel=False,
        facts={
            "auth": "oidc", "token_validation": "pinned", "object_authz": "owner-check", "transport": "tls",
            "input_handling": "raw-forwarded", "secrets_source": "env", "command_signing": "n/a",
            "field_protection": "plaintext", "egress_allowlist": False, "rate_limit": False,
            "log_redaction": True, "audit_log": False, "dependency_pinning": False, "signed_artifacts": True,
            "update_signing": "n/a", "debug_endpoints": False, "default_creds": False, "crypto": "modern",
            "ci_scans": ["sast"], "data_exposure": "overbroad",
        },
        owner="Voyage Planning",
    ),
    _svc(
        id="operator-console", name="Operator console", zone="Operator access",
        data="Command and voyage UI; operator sessions", criticality=3,
        stores_sensitive=True, outbound_fetch=False, uses_crypto=True, audit_required=False,
        internet_facing=True, web=True, edge=False, command_channel=False,
        facts={
            "auth": "oidc", "token_validation": "alg-any", "object_authz": "role-only", "transport": "tls",
            "input_handling": "validated", "secrets_source": "kms", "command_signing": "n/a",
            "field_protection": "encrypted-at-rest", "egress_allowlist": True, "rate_limit": True,
            "log_redaction": False, "audit_log": False, "dependency_pinning": True, "signed_artifacts": True,
            "update_signing": "n/a", "debug_endpoints": True, "default_creds": False, "crypto": "modern",
            "ci_scans": ["sast", "secrets", "sca", "dast"], "data_exposure": "overbroad",
        },
        owner="Operator Experience",
    ),
    _svc(
        id="ais-data-pipeline", name="AIS data pipeline", zone="Data tier",
        data="AIS, weather and sensor events", criticality=3,
        stores_sensitive=True, outbound_fetch=True, uses_crypto=True, audit_required=False,
        internet_facing=False, web=False, edge=False, command_channel=False,
        facts={
            "auth": "service", "token_validation": "n/a", "object_authz": "owner-check", "transport": "tls",
            "input_handling": "raw-forwarded", "secrets_source": "env", "command_signing": "n/a",
            "field_protection": "plaintext", "egress_allowlist": True, "rate_limit": True,
            "log_redaction": True, "audit_log": False, "dependency_pinning": True, "signed_artifacts": True,
            "update_signing": "n/a", "debug_endpoints": False, "default_creds": False, "crypto": "weak",
            "ci_scans": ["sast", "sca"], "data_exposure": "minimised",
        },
        owner="Data Platform",
    ),
]

# Three design briefs for the secure design review step.
DESIGN_SAMPLES: dict[str, dict[str, Any]] = {
    "command_edge_v2": {
        "title": "Command relay v2: signed commands to edge agents",
        "summary": "New service that queues operator commands and pushes them to edge agents over the satellite downlink.",
        "facts": {
            "threat_model": "missing", "auth": "mtls", "object_authz": "role-only",
            "command_signing": "sig-only", "secrets_source": "env", "input_validation": "schema",
            "field_protection": "field-encrypted", "transport": "mtls", "token_validation": "pinned",
            "audit_log": "plain", "egress_allowlist": True, "rate_limit": True,
            "ci_scans": ["sast", "sca"], "dependency_pinning": False, "update_signing": True,
            "log_redaction": True, "debug_endpoints": False, "default_creds": False,
        },
    },
    "telemetry_v2": {
        "title": "Telemetry ingest v2: regional ingest path",
        "summary": "Second ingest path for vessels in a new ocean region, reusing the existing schema and queue.",
        "facts": {
            "threat_model": "updated", "auth": "mtls", "object_authz": "per-object",
            "command_signing": "n/a", "secrets_source": "vault", "input_validation": "schema",
            "field_protection": "field-encrypted", "transport": "tls", "token_validation": "pinned",
            "audit_log": "hash-chain", "egress_allowlist": False, "rate_limit": True,
            "ci_scans": ["sast", "dast", "sca", "secrets", "codeql"], "dependency_pinning": True,
            "update_signing": "n/a", "log_redaction": True, "debug_endpoints": False, "default_creds": False,
        },
    },
    "voyage_plan_hardened": {
        "title": "Voyage planning API: hardened rebuild",
        "summary": "Rebuild of the voyage planning API with the review findings closed before first deploy.",
        "facts": {
            "threat_model": "updated", "auth": "oidc-mfa", "object_authz": "per-object",
            "command_signing": "n/a", "secrets_source": "vault", "input_validation": "schema",
            "field_protection": "field-encrypted", "transport": "tls", "token_validation": "pinned",
            "audit_log": "hash-chain", "egress_allowlist": True, "rate_limit": True,
            "ci_scans": ["sast", "dast", "sca", "secrets", "codeql"], "dependency_pinning": True,
            "update_signing": "n/a", "log_redaction": True, "debug_endpoints": False, "default_creds": False,
        },
    },
}


def rating_for(likelihood: int, impact: int) -> str:
    score = likelihood * impact
    for floor, name in RATING_BANDS:
        if score >= floor:
            return name
    return "Low"


def service(sid: str) -> dict[str, Any] | None:
    return next((s for s in SERVICES if s["id"] == sid), None)
