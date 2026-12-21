from __future__ import annotations

LAYERS = ["network", "endpoint", "identity", "application", "data", "cloud"]

# Synthetic estate: fictional systems of a municipal ERP and payments vendor.
# level per layer: 0 none, 1 partial, 2 in place.
STACKS: list[dict] = [
    {"id": "payments-gateway", "name": "Payments gateway", "tech": "Go on containers", "year": 2022,
     "hosting": "AWS us-east", "regions": ["US"], "data": ["card", "payments"],
     "features": ["os_agent", "http", "oidc", "container", "cloud_api", "code_access", "inline"],
     "level": {"network": 2, "endpoint": 1, "identity": 2, "application": 1, "data": 1, "cloud": 1},
     "pan": {"stores": False, "processes": True, "transmits": True}, "can_tokenize": False},
    {"id": "payroll-engine", "name": "Payroll engine", "tech": ".NET Framework 4.6, Windows Server 2012",
     "year": 2012, "hosting": "customer data centre / hosted VM", "regions": ["US"], "data": ["payroll"],
     "features": ["os_agent", "inline", "code_access"],
     "level": {"network": 1, "endpoint": 0, "identity": 0, "application": 0, "data": 0, "cloud": 0},
     "pan": {"stores": False, "processes": False, "transmits": False}, "can_tokenize": False},
    {"id": "citizen-portal", "name": "Citizen portal", "tech": "ASP.NET Core 8 on Azure App Service",
     "year": 2021, "hosting": "Azure", "regions": ["US", "AU", "NZ"], "data": ["citizen", "payments"],
     "features": ["http", "oidc", "cloud_api", "code_access", "inline"],
     "level": {"network": 1, "endpoint": 2, "identity": 1, "application": 1, "data": 1, "cloud": 1},
     "pan": {"stores": False, "processes": False, "transmits": True}, "can_tokenize": True},
    {"id": "utility-billing", "name": "Utility billing", "tech": "Java 8 on Tomcat 8", "year": 2009,
     "hosting": "VMware VMs", "regions": ["US"], "data": ["payments", "citizen", "card"],
     "features": ["os_agent", "http", "code_access", "inline"],
     "level": {"network": 1, "endpoint": 1, "identity": 0, "application": 0, "data": 0, "cloud": 0},
     "pan": {"stores": True, "processes": True, "transmits": True}, "can_tokenize": True},
    {"id": "legacy-receivables", "name": "Legacy receivables", "tech": "Classic ASP and VB6, Windows 2008 R2",
     "year": 2003, "hosting": "customer data centre", "regions": ["US"], "data": ["payments", "card"],
     "features": ["inline"],
     "level": {"network": 1, "endpoint": 0, "identity": 0, "application": 0, "data": 0, "cloud": 0},
     "pan": {"stores": True, "processes": True, "transmits": True}, "can_tokenize": True},
    {"id": "permits-cases", "name": "Permits and cases", "tech": "PHP 7.2 on LAMP", "year": 2016,
     "hosting": "Linux VMs", "regions": ["US", "NZ"], "data": ["citizen"],
     "features": ["os_agent", "http", "code_access", "inline"],
     "level": {"network": 1, "endpoint": 1, "identity": 0, "application": 0, "data": 1, "cloud": 0},
     "pan": {"stores": False, "processes": False, "transmits": False}, "can_tokenize": False},
    {"id": "gl-erp-core", "name": "General ledger core", "tech": "Oracle 11g, PL/SQL and Forms", "year": 2008,
     "hosting": "Linux VMs", "regions": ["US", "AU"], "data": ["financial", "payroll"],
     "features": ["os_agent", "inline"],
     "level": {"network": 2, "endpoint": 1, "identity": 1, "application": 0, "data": 1, "cloud": 0},
     "pan": {"stores": False, "processes": False, "transmits": False}, "can_tokenize": False},
    {"id": "reporting-bi", "name": "Reporting and BI", "tech": "Python, Metabase on containers", "year": 2020,
     "hosting": "AWS us-west", "regions": ["US", "AU", "NZ"], "data": ["financial", "citizen", "payroll"],
     "features": ["os_agent", "http", "oidc", "container", "cloud_api", "code_access", "inline"],
     "level": {"network": 1, "endpoint": 1, "identity": 2, "application": 1, "data": 0, "cloud": 1},
     "pan": {"stores": False, "processes": False, "transmits": False}, "can_tokenize": False},
    {"id": "mobile-api", "name": "Mobile payments API", "tech": "Node 20 on AWS Lambda", "year": 2023,
     "hosting": "AWS us-east", "regions": ["US"], "data": ["payments", "citizen"],
     "features": ["http", "oidc", "cloud_api", "code_access"],
     "level": {"network": 1, "endpoint": 2, "identity": 2, "application": 1, "data": 1, "cloud": 1},
     "pan": {"stores": False, "processes": False, "transmits": True}, "can_tokenize": True},
    {"id": "au-payroll-hub", "name": "Australian payroll hub", "tech": "Java 17 on Azure VMs", "year": 2019,
     "hosting": "Azure Australia East", "regions": ["AU"], "data": ["payroll", "citizen"],
     "features": ["os_agent", "http", "oidc", "cloud_api", "code_access", "inline"],
     "level": {"network": 1, "endpoint": 1, "identity": 1, "application": 0, "data": 0, "cloud": 1},
     "pan": {"stores": False, "processes": False, "transmits": False}, "can_tokenize": False},
    {"id": "nz-collections", "name": "NZ collections batch", "tech": "RPG on IBM i with SFTP drops", "year": 1999,
     "hosting": "hosted IBM i", "regions": ["NZ"], "data": ["payments", "card"],
     "features": [],
     "level": {"network": 1, "endpoint": 0, "identity": 0, "application": 0, "data": 0, "cloud": 0},
     "pan": {"stores": True, "processes": False, "transmits": True}, "can_tokenize": True},
    {"id": "corp-it", "name": "Corporate IT", "tech": "Microsoft 365, laptops, Intune", "year": 2018,
     "hosting": "SaaS and endpoints", "regions": ["US"], "data": ["internal"],
     "features": ["os_agent", "oidc", "cloud_api"],
     "level": {"network": 1, "endpoint": 2, "identity": 2, "application": 1, "data": 1, "cloud": 1},
     "pan": {"stores": False, "processes": False, "transmits": False}, "can_tokenize": False},
]

SENSITIVITY = {"card": 5, "payroll": 4, "citizen": 4, "payments": 4, "financial": 3, "internal": 1}
REGION_REGIME = {
    "US": "State privacy and breach-notification laws; PCI DSS for card data",
    "AU": "Privacy Act 1988 and Notifiable Data Breaches scheme",
    "NZ": "Privacy Act 2020 with 72-hour breach notification",
}

# Each capability closes one layer. Methods are tried fastest first; a stack gets the first
# method whose required features it has.
CAPABILITIES: list[dict] = [
    {"id": "segmentation", "name": "Micro-segmentation and egress allow-lists", "layer": "network", "methods": [
        {"how": "cloud security groups and policy as code", "needs": ["cloud_api"], "days": 3},
        {"how": "host firewall policy through the existing agent", "needs": ["os_agent"], "days": 6},
        {"how": "inline firewall in front of the host", "needs": ["inline"], "days": 12}]},
    {"id": "edr", "name": "Endpoint detection and response", "layer": "endpoint", "methods": [
        {"how": "managed EDR sensor", "needs": ["os_agent"], "days": 4},
        {"how": "network detection on the host's traffic, no agent", "needs": ["inline"], "days": 14}]},
    {"id": "sso-mfa", "name": "Single sign-on with phishing-resistant MFA", "layer": "identity", "methods": [
        {"how": "OIDC federation to the identity provider", "needs": ["oidc"], "days": 3},
        {"how": "identity-aware reverse proxy in front of the web tier", "needs": ["http", "inline"], "days": 7},
        {"how": "privileged access broker with session recording", "needs": ["inline"], "days": 15}]},
    {"id": "waf-sast", "name": "WAF with dependency and code scanning", "layer": "application", "methods": [
        {"how": "managed WAF plus scanning in the pipeline", "needs": ["http", "code_access"], "days": 5},
        {"how": "WAF in virtual-patch mode only", "needs": ["http"], "days": 8},
        {"how": "compensating file integrity monitoring", "needs": ["os_agent"], "days": 10}]},
    {"id": "data-protection", "name": "Field encryption and tokenization", "layer": "data", "methods": [
        {"how": "tokenize at the payment edge, keep tokens only", "needs": ["can_tokenize", "inline"], "days": 9},
        {"how": "envelope encryption through the cloud key service", "needs": ["cloud_api"], "days": 8},
        {"how": "transparent database encryption", "needs": ["os_agent"], "days": 12}]},
    {"id": "cspm-logs", "name": "Cloud posture checks and central logging", "layer": "cloud", "methods": [
        {"how": "posture scanner with log export to the SIEM", "needs": ["cloud_api"], "days": 3},
        {"how": "syslog forwarder to the SIEM", "needs": ["os_agent"], "days": 5},
        {"how": "scheduled file export collected by the SIEM", "needs": ["inline"], "days": 10}]},
]
