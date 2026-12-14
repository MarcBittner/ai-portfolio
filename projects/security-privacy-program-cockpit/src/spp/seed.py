from datetime import date

AS_OF = date(2026, 12, 14)
STALE_DAYS = 180
APPETITE = 8
CSF = {"GV": "Govern", "ID": "Identify", "PR": "Protect", "DE": "Detect", "RS": "Respond", "RC": "Recover"}

# id, title, CSF function, ISO 27001:2022 Annex A, SOC 2 criteria, owner, state, evidence date
_C = [
    ("G01", "Security and privacy policy set approved annually", "GV", "A.5.1", "CC1.1", "CISO office", "operating", "2026-09-10"),
    ("G02", "Risk register reviewed quarterly with executives", "GV", "6.1.2", "CC3.2", "GRC", "operating", "2026-10-02"),
    ("G03", "Board and Audit Committee risk reporting", "GV", "9.3", "CC1.2", "CISO office", "designed", "2026-06-30"),
    ("G04", "Third-party security and privacy review before contract", "GV", "A.5.19-22", "CC9.2", "Vendor mgmt", "designed", "2026-08-15"),
    ("G05", "AI tool security and privacy requirements", "GV", "A.5.23", "CC9.2", "AI governance", "designed", "2026-11-05"),
    ("I01", "Asset inventory including cloud accounts", "ID", "A.5.9", "CC6.1", "IT ops", "operating", "2026-11-20"),
    ("I02", "Data map and records of processing", "ID", "A.5.34", "P1.1", "Privacy", "designed", "2026-07-22"),
    ("I03", "Vulnerability management with remediation SLAs", "ID", "A.8.8", "CC7.1", "SecOps", "operating", "2026-12-01"),
    ("I04", "Privacy impact assessments for new processing", "ID", "A.5.34", "P2.1", "Privacy", "designed", "2026-09-30"),
    ("P01", "SSO and MFA for every workforce and agent account", "PR", "A.8.5", "CC6.1", "IAM", "operating", "2026-12-05"),
    ("P02", "Quarterly privileged access review", "PR", "A.5.18", "CC6.3", "IAM", "operating", "2026-04-20"),
    ("P03", "Secure development and threat modeling standard", "PR", "A.8.25", "CC8.1", "AppSec", "designed", "2026-10-12"),
    ("P04", "Encryption at rest and in transit", "PR", "A.8.24", "CC6.7", "Platform", "operating", "2026-11-02"),
    ("P05", "Security and privacy training with phishing simulation", "PR", "A.6.3", "CC1.4", "Awareness", "operating", "2026-06-01"),
    ("P06", "Endpoint protection and device management", "PR", "A.8.1", "CC6.8", "IT ops", "operating", "2026-11-28"),
    ("P07", "Data retention and deletion enforcement", "PR", "A.8.10", "P4.2", "Privacy", "gap", "2026-01-15"),
    ("D01", "24/7 monitoring and detection", "DE", "A.8.16", "CC7.2", "SecOps", "operating", "2026-12-10"),
    ("D02", "Threat intelligence feed tied to detections", "DE", "A.5.7", "CC7.2", "SecOps", "designed", "2026-09-01"),
    ("D03", "Security log retention and review", "DE", "A.8.15", "CC7.2", "SecOps", "operating", "2026-10-15"),
    ("R01", "Incident response plan", "RS", "A.5.24", "CC7.3", "SecOps", "operating", "2026-05-12"),
    ("R02", "Annual incident tabletop exercise", "RS", "A.5.27", "CC7.4", "SecOps", "gap", "2025-09-18"),
    ("R03", "Breach notification procedure with Legal and Communications", "RS", "A.5.26", "P6.3", "Legal", "designed", "2026-08-02"),
    ("R04", "Data subject request workflow", "RS", "A.5.34", "P5.1", "Privacy", "operating", "2026-11-18"),
    ("V01", "Backup and restore testing", "RC", "A.8.13", "A1.3", "Platform", "operating", "2026-08-30"),
    ("V02", "Disaster recovery plan test", "RC", "A.5.30", "A1.2", "Platform", "gap", "2025-11-10"),
]
CONTROLS = [dict(zip(("id", "title", "csf", "iso", "soc2", "owner", "state", "evidence"), c, strict=True)) for c in _C]

# id, title, likelihood, impact, controls, owner
_R = [
    ("K1", "Agent account takeover leads to fraudulent wire instructions", 4, 5, ["P01", "P02", "D01"], "CISO"),
    ("K2", "Ransomware on the transaction platform", 3, 5, ["V01", "V02", "D01", "P06"], "CISO"),
    ("K3", "Regulator action over missed data subject request deadlines", 3, 4, ["R04", "I02"], "Privacy lead"),
    ("K4", "Personal data kept beyond the retention policy", 4, 3, ["P07", "I02"], "Privacy lead"),
    ("K5", "Vendor or AI tool holds agent PII without a DPA or trains on it", 4, 4, ["G04", "G05"], "Vendor mgmt"),
    ("K6", "Insecure release exposes transaction data", 3, 4, ["P03", "I03"], "AppSec"),
    ("K7", "Phishing of independent agents", 5, 3, ["P05", "P01"], "Awareness"),
    ("K8", "Breach notified late in one of three jurisdictions", 2, 5, ["R03", "R01", "R02"], "Legal"),
    ("K9", "SOX control deficiency in financial systems", 2, 4, ["G02", "G03"], "GRC"),
    ("K10", "Long outage without a tested recovery plan", 2, 4, ["V02", "V01"], "Platform"),
]
RISKS = [dict(zip(("id", "title", "likelihood", "impact", "controls", "owner"), r, strict=True)) for r in _R]

# id, jurisdiction, type, days ago received, status, extended
_D = [
    ("DS-1041", "CCPA/CPRA", "delete", 51, "collecting", False),
    ("DS-1042", "GDPR", "access", 34, "review", False),
    ("DS-1043", "PIPEDA", "access", 12, "verifying", False),
    ("DS-1044", "CCPA/CPRA", "access", 20, "collecting", False),
    ("DS-1045", "GDPR", "delete", 27, "collecting", False),
    ("DS-1046", "PIPEDA", "correct", 29, "review", False),
    ("DS-1047", "US state", "opt-out", 6, "received", False),
    ("DS-1048", "CCPA/CPRA", "access", 41, "review", False),
    ("DS-1049", "GDPR", "access", 8, "verifying", False),
    ("DS-1050", "PIPEDA", "delete", 3, "received", False),
    ("DS-1051", "GDPR", "correct", 40, "collecting", True),
    ("DS-1052", "US state", "delete", 33, "review", False),
    ("DS-1053", "CCPA/CPRA", "opt-out", 61, "closed", False),
    ("DS-1054", "GDPR", "access", 22, "closed", False),
]
DSARS = [dict(zip(("id", "jurisdiction", "type", "ago", "status", "extended"), d, strict=True)) for d in _D]
DSAR_DAYS = {"CCPA/CPRA": (45, 45), "GDPR": (30, 60), "PIPEDA": (30, 30), "US state": (45, 15)}
DSAR_FLOW = ["received", "verifying", "collecting", "review", "closed"]

# id, activity, data, subjects, jurisdictions, retention days, oldest record days, PIA, cross-border mechanism
_A = [
    ("A1", "Agent onboarding and licensing checks", "ID documents, licence numbers", "agents", ["US", "CA"], 2555, 1900, "2026-03-04", "n/a"),
    ("A2", "Transaction documents and e-signature", "Names, addresses, financial terms", "clients", ["US", "CA", "UK"], 2555, 2300, "2025-11-19", "SCCs"),
    ("A3", "Lead generation and marketing automation", "Contact details, browsing data", "prospects", ["US", "CA", "EU"], 730, 1420, None, "none"),
    ("A4", "AI notetaker on agent and client calls", "Voice recordings, transcripts", "agents, clients", ["US", "CA", "EU"], 90, 140, None, "none"),
    ("A5", "Payroll and agent commission payments", "Bank details, tax identifiers", "agents", ["US", "CA"], 2555, 2100, "2026-01-27", "n/a"),
    ("A6", "Customer-support chatbot", "Chat transcripts, account ids", "agents, clients", ["US", "CA", "UK"], 365, 410, None, "none"),
    ("A7", "Security logging and monitoring", "IP addresses, device ids", "agents, employees", ["US", "CA", "EU"], 365, 350, "2026-05-16", "SCCs"),
    ("A8", "Background checks", "Criminal-record checks, ids", "agents, employees", ["US"], 1095, 1000, "2026-08-21", "n/a"),
]
ACTIVITIES = [dict(zip(("id", "name", "data", "subjects", "regions", "retention", "oldest", "pia", "transfer"), a, strict=True)) for a in _A]

# id, name, data class, DPA, SSO, SOC 2 report date, AI use, no-training commitment, subprocessors listed, breach notice hours
_V = [
    ("V1", "E-signature platform", "pii", True, True, "2026-04-30", "none", True, True, 48),
    ("V2", "Marketing automation suite", "pii", True, True, "2025-09-12", "assistive", True, True, 72),
    ("V3", "AI call notetaker", "pii", False, False, None, "trains", False, False, None),
    ("V4", "Transaction document storage", "pii", True, True, "2026-07-08", "none", True, True, 24),
    ("V5", "Lead data broker", "pii", False, False, None, "none", True, False, None),
    ("V6", "Payroll and payments provider", "financial", True, True, "2026-09-02", "none", True, True, 72),
    ("V7", "Support chatbot vendor", "pii", True, True, "2026-02-20", "trains", False, True, 96),
    ("V8", "Internal wiki", "none", True, True, "2026-10-01", "assistive", True, True, 72),
]
VENDORS = [dict(zip(("id", "name", "data", "dpa", "sso", "soc2", "ai", "no_train", "subs", "notice_h"), v, strict=True)) for v in _V]

# authority, hours after discovery, basis (internal planning targets, not legal advice)
BREACH_RULES = {
    "EU": [("Supervisory authority (GDPR)", 72, "Art. 33: without undue delay, within 72 hours where feasible"),
           ("Affected individuals if high risk (GDPR)", 120, "Art. 34: without undue delay; internal target 5 days")],
    "UK": [("ICO (UK GDPR)", 72, "within 72 hours where feasible")],
    "CA": [("Privacy Commissioner (PIPEDA)", 72, "as soon as feasible where real risk of significant harm; internal target 72 hours"),
           ("Affected individuals (PIPEDA)", 120, "as soon as feasible; internal target 5 days")],
    "US": [("Affected residents (US state laws)", 720, "most state laws set 30 to 60 days; internal target 30 days"),
           ("State attorneys general", 720, "where thresholds are met; internal target 30 days")],
}
BREACH_SCENARIOS = [
    {"id": "b1", "title": "Agent account takeover exposes client contact data", "regions": ["US", "CA", "EU"], "hours_ago": 30},
    {"id": "b2", "title": "Misconfigured storage bucket with transaction documents", "regions": ["US", "CA", "UK"], "hours_ago": 70},
    {"id": "b3", "title": "Lost laptop with an unencrypted agent export", "regions": ["US"], "hours_ago": 760},
]
