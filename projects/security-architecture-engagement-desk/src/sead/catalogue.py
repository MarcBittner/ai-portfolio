"""Controls, threats and the synthetic application portfolio.

Framework references are a starter mapping for a first design conversation, not an audit result.
"""

CONTROLS = {
    "authz_object_level": {
        "name": "Object-level authorization on every request",
        "nist": "AC-3", "cis": "6.8", "ccm": "IAM-05", "iso": "A.8.3",
        "proof": "Test that user A cannot read or change user B's record through every endpoint.",
    },
    "encryption": {
        "name": "Encryption in transit and at rest",
        "nist": "SC-8, SC-28", "cis": "3.10, 3.11", "ccm": "CEK-03", "iso": "A.8.24",
        "proof": "TLS configuration scan plus storage encryption setting exported from the cloud account.",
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
        "proof": "Benchmark scan report for the subscription or account, with exceptions listed.",
    },
    "sca_in_ci": {
        "name": "Dependency and image scanning in the pipeline, with a fix deadline",
        "nist": "RA-5, SI-2", "cis": "16.4", "ccm": "TVM-05", "iso": "A.8.8",
        "proof": "Pipeline run showing the scan, and the policy that fails the build above an agreed severity.",
    },
    "sso_mfa": {
        "name": "Single sign-on with multi-factor authentication",
        "nist": "IA-2", "cis": "6.3", "ccm": "IAM-14", "iso": "A.8.5",
        "proof": "Identity provider policy export showing MFA required for the application.",
    },
    "pinned_pipeline": {
        "name": "Pinned third-party pipeline actions, least-privilege tokens, no long-lived cloud keys",
        "nist": "SR-3, SI-7", "cis": "16.5", "ccm": "AIS-06", "iso": "A.5.21",
        "proof": "Workflow review (this page) is clean; cloud login uses short-lived federation.",
    },
    "central_logging": {
        "name": "Central security logging with alerting",
        "nist": "AU-2, SI-4", "cis": "8.2", "ccm": "LOG-03", "iso": "A.8.15",
        "proof": "A sign-in failure and an authorization failure both appear in the central log within a minute.",
    },
    "egress_allowlist": {
        "name": "Outbound request allow-list for anything that fetches a URL",
        "nist": "SC-7", "cis": "13.4", "ccm": "IVS-03", "iso": "A.8.22",
        "proof": "Request to a metadata address and to a private range is refused in a test.",
    },
    "rate_limit_waf": {
        "name": "Rate limiting and a web application firewall at the edge",
        "nist": "SC-5", "cis": "13.10", "ccm": "IVS-03", "iso": "A.8.20",
        "proof": "Burst test shows throttling; WAF rules in blocking mode, not detect-only.",
    },
    "mobile_storage": {
        "name": "Secure on-device storage and certificate pinning",
        "nist": "SC-28", "cis": "3.6", "ccm": "-", "iso": "A.8.24",
        "proof": "Mobile app security test (MASVS storage and network) with no tokens in plain storage.",
    },
    "secrets_vault": {
        "name": "Secrets in a vault with scanning of code and pipelines",
        "nist": "IA-5, SC-12", "cis": "3.11", "ccm": "-", "iso": "A.5.17",
        "proof": "Secret scanner on every push; no credential in repository history; rotation date recorded.",
    },
    "segmentation": {
        "name": "Network segmentation between tiers",
        "nist": "SC-7", "cis": "12.2", "ccm": "IVS-03", "iso": "A.8.22",
        "proof": "Network diagram matches the effective security group or firewall rules.",
    },
}

DATA_IMPACT = {"public": 1, "internal": 2, "confidential": 4, "regulated": 5}

THREATS = [
    {"id": "TH-01", "title": "Users reach other users' records", "stride": "Elevation of privilege", "owasp": "A01 Broken Access Control",
     "control": "authz_object_level", "likelihood": 3, "when": lambda a: a["multi_user"]},
    {"id": "TH-02", "title": "Sensitive data exposed in transit or at rest", "stride": "Information disclosure", "owasp": "A02 Cryptographic Failures",
     "control": "encryption", "likelihood": 2, "when": lambda a: DATA_IMPACT[a["data"]] >= 4},
    {"id": "TH-03", "title": "Injection through user-controlled input", "stride": "Tampering", "owasp": "A03 Injection",
     "control": "param_queries", "likelihood": 3, "when": lambda a: a["has_db"] and a["kind"] != "pipeline"},
    {"id": "TH-04", "title": "Design flaw that no later test will find", "stride": "All", "owasp": "A04 Insecure Design",
     "control": "threat_model", "likelihood": 3, "when": lambda a: a["in_design"]},
    {"id": "TH-05", "title": "Cloud service left in an unsafe default configuration", "stride": "Information disclosure", "owasp": "A05 Security Misconfiguration",
     "control": "cis_baseline", "likelihood": 3, "when": lambda a: True},
    {"id": "TH-06", "title": "Known-vulnerable dependency ships to production", "stride": "Tampering", "owasp": "A06 Vulnerable and Outdated Components",
     "control": "sca_in_ci", "likelihood": 4, "when": lambda a: a["ci"]},
    {"id": "TH-07", "title": "Account takeover through weak authentication", "stride": "Spoofing", "owasp": "A07 Identification and Authentication Failures",
     "control": "sso_mfa", "likelihood": 3, "when": lambda a: a["auth"] in ("password", "api-key")},
    {"id": "TH-08", "title": "Poisoned pipeline or compromised third-party action", "stride": "Tampering", "owasp": "A08 Software and Data Integrity Failures",
     "control": "pinned_pipeline", "likelihood": 3, "when": lambda a: a["ci"]},
    {"id": "TH-09", "title": "An attack leaves no trace to investigate", "stride": "Repudiation", "owasp": "A09 Security Logging and Monitoring Failures",
     "control": "central_logging", "likelihood": 3, "when": lambda a: True},
    {"id": "TH-10", "title": "Server fetches an attacker-chosen URL", "stride": "Information disclosure", "owasp": "A10 Server-Side Request Forgery",
     "control": "egress_allowlist", "likelihood": 3, "when": lambda a: a["fetches_urls"]},
    {"id": "TH-11", "title": "Service knocked offline by request floods", "stride": "Denial of service", "owasp": "A04 Insecure Design",
     "control": "rate_limit_waf", "likelihood": 3, "when": lambda a: a["internet"]},
    {"id": "TH-12", "title": "Tokens or data recovered from a lost device", "stride": "Information disclosure", "owasp": "MASVS-STORAGE",
     "control": "mobile_storage", "likelihood": 3, "when": lambda a: a["kind"] == "mobile"},
    {"id": "TH-13", "title": "Credentials found in code or pipeline logs", "stride": "Information disclosure", "owasp": "CICD-SEC-6 Insufficient Credential Hygiene",
     "control": "secrets_vault", "likelihood": 3, "when": lambda a: a["ci"]},
    {"id": "TH-14", "title": "One compromised tier gives access to all tiers", "stride": "Elevation of privilege", "owasp": "A05 Security Misconfiguration",
     "control": "segmentation", "likelihood": 2, "when": lambda a: a["internal_services"]},
]

APPS = [
    {"id": "customer-portal", "name": "Customer portal", "kind": "web", "owner": "Digital channels", "cloud": "Azure", "data": "regulated",
     "internet": True, "auth": "password", "multi_user": True, "has_db": True, "fetches_urls": False, "ci": True, "in_design": False,
     "internal_services": True, "criticality": 4, "controls": ["encryption", "central_logging", "rate_limit_waf", "cis_baseline", "secrets_vault"],
     "blurb": "Customers see statements and change contact details. Password sign-in, relational database, GitHub Actions deployment."},
    {"id": "claims-mobile", "name": "Claims mobile app", "kind": "mobile", "owner": "Claims", "cloud": "AWS", "data": "confidential",
     "internet": True, "auth": "sso-oidc", "multi_user": True, "has_db": True, "fetches_urls": False, "ci": True, "in_design": False,
     "internal_services": False, "criticality": 3, "controls": ["sso_mfa", "encryption", "authz_object_level", "sca_in_ci", "pinned_pipeline"],
     "blurb": "Policyholders photograph damage and track a claim. Sign-in through the company identity provider."},
    {"id": "partner-api", "name": "Partner integration API", "kind": "api", "owner": "Integration", "cloud": "AWS", "data": "confidential",
     "internet": True, "auth": "api-key", "multi_user": True, "has_db": True, "fetches_urls": True, "ci": True, "in_design": False,
     "internal_services": True, "criticality": 4, "controls": ["rate_limit_waf", "central_logging"],
     "blurb": "Partners post orders and register webhook callbacks the platform calls. Static API keys per partner."},
    {"id": "reporting-workbench", "name": "Internal reporting workbench", "kind": "web", "owner": "Finance IT", "cloud": "Google Cloud", "data": "internal",
     "internet": False, "auth": "sso-oidc", "multi_user": True, "has_db": True, "fetches_urls": False, "ci": False, "in_design": False,
     "internal_services": False, "criticality": 2, "controls": ["sso_mfa", "cis_baseline", "authz_object_level", "central_logging"],
     "blurb": "Analysts query a warehouse behind the corporate network. Single sign-on already enforced."},
    {"id": "payments-batch", "name": "Payments batch pipeline", "kind": "pipeline", "owner": "Payments", "cloud": "Azure", "data": "regulated",
     "internet": False, "auth": "mtls", "multi_user": False, "has_db": True, "fetches_urls": False, "ci": True, "in_design": True,
     "internal_services": True, "criticality": 5, "controls": ["encryption", "segmentation"],
     "blurb": "Nightly settlement files move between internal tiers. Design is not yet reviewed; build starts next quarter."},
    {"id": "campaign-site", "name": "Campaign microsite", "kind": "web", "owner": "Marketing", "cloud": "Azure", "data": "public",
     "internet": True, "auth": "none", "multi_user": False, "has_db": False, "fetches_urls": False, "ci": True, "in_design": False,
     "internal_services": False, "criticality": 1, "controls": ["rate_limit_waf", "cis_baseline", "central_logging", "sca_in_ci", "pinned_pipeline", "secrets_vault"],
     "blurb": "Static marketing pages. Public content, no sign-in, no database."},
]
BY_APP = {a["id"]: a for a in APPS}
BY_THREAT = {t["id"]: t for t in THREATS}
