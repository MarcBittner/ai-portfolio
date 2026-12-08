INITIATIVES = {
    "uw": "Underwriting intake",
    "claims": "Claims triage",
    "broker": "Broker portal",
    "evidence": "Compliance evidence",
}
CLASSES = ["public", "internal", "npi", "phi"]
BLAST = ["low", "medium", "high"]

# id, initiative, title, class, blast, spec_clarity, test_coverage, days, value
ITEMS = [
    ("W1", "uw", "Parse broker submission PDFs into the application schema", "npi", "medium", 0.8, 0.7, 6, 90),
    ("W2", "uw", "Rating-engine rule change for cyber liability limits", "internal", "high", 0.6, 0.5, 5, 95),
    ("W3", "uw", "Add appetite checks to the intake form", "internal", "low", 0.9, 0.8, 3, 40),
    ("W4", "claims", "Summarise first notice of loss for adjusters", "phi", "medium", 0.7, 0.6, 5, 85),
    ("W5", "claims", "Reserve-setting suggestion model", "phi", "high", 0.4, 0.3, 9, 100),
    ("W6", "claims", "Duplicate-claim detector", "npi", "medium", 0.8, 0.75, 4, 60),
    ("W7", "broker", "Quote status email templates", "public", "low", 0.95, 0.9, 2, 25),
    ("W8", "broker", "Broker self-service document upload", "npi", "medium", 0.7, 0.65, 6, 70),
    ("W9", "broker", "Move portal sessions to the new identity provider", "internal", "high", 0.8, 0.4, 7, 80),
    ("W10", "evidence", "Collect change-approval evidence for the audit window", "internal", "low", 0.9, 0.85, 3, 75),
    ("W11", "evidence", "Access-review export for the state cybersecurity filing", "npi", "medium", 0.85, 0.7, 4, 90),
    ("W12", "evidence", "Audit-log retention check for claim notes", "phi", "low", 0.9, 0.8, 3, 65),
    ("W13", "uw", "Translate legacy referral rules to the rules service", "internal", "medium", 0.5, 0.35, 8, 55),
    ("W14", "claims", "Adjuster note redaction before model calls", "phi", "low", 0.85, 0.8, 3, 70),
]

SCENARIOS = {
    "phi_workspace": "Approve a PHI-safe agent workspace (masked fixtures, audit log, no egress)",
    "lose_engineer": "An engineer leaves mid-quarter",
    "reviewer_agent": "Add a second-pass reviewer agent for low-risk changes",
    "audit_freeze": "SOC 2 audit window: no agent changes to high-blast items",
}

# base capacity for the 4-week window
ENGINEERS = 6
HOURS_PER_ENGINEER = 45
AGENT_RUNS = 200

CONTROLS = {
    "soc2": "SOC 2 CC8.1: every change has an independent approver",
    "hipaa": "HIPAA 164.312: access control and audit trail for PHI",
    "nycrr": "23 NYCRR 500: access limits and audit of nonpublic information",
}

LABELLED = [
    ("Classify claimant medical notes before the adjuster opens the file", "claims", "phi", "medium"),
    ("Show diagnosis codes from the injury report on the claim page", "claims", "phi", "medium"),
    ("Fix typo in the quote email footer", "broker", "public", "low"),
    ("Change the premium calculation for professional liability retentions", "uw", "internal", "high"),
    ("Export broker tax IDs and bank details for the carrier report", "broker", "npi", "medium"),
    ("Build the quarterly SOC 2 evidence bundle", "evidence", "internal", "low"),
    ("Let adjusters search prior claims by claimant name and social security number", "claims", "npi", "medium"),
    ("Update appetite rules for dental offices", "uw", "internal", "medium"),
    ("Rotate the portal signing keys", "broker", "internal", "high"),
    ("Redact patient identifiers from uploaded medical bills", "claims", "phi", "low"),
    ("Show the status page link in the broker footer", "broker", "public", "low"),
    ("Prove that terminated staff lost access within a day", "evidence", "npi", "medium"),
]

HELD_OUT = [
    ("Extract treatment dates from hospital invoices attached to claims", "claims", "phi", "medium"),
    ("Add a loading spinner to the broker dashboard", "broker", "public", "low"),
    ("Change deductible logic in the rating service for cyber policies", "uw", "internal", "high"),
    ("Pull applicant social security numbers into the underwriting file", "uw", "npi", "medium"),
    ("Prepare the penetration-test evidence folder for the auditors", "evidence", "internal", "low"),
    ("Suggest claim reserves from injury severity", "claims", "phi", "high"),
    ("Rewrite the welcome email for new brokers", "broker", "public", "low"),
    ("Show bank account numbers in the payment reconciliation view", "broker", "npi", "medium"),
    ("Log every read of medical attachments", "evidence", "phi", "low"),
    ("Switch the broker login flow to the new identity provider", "broker", "internal", "high"),
    ("Add a column for policy limits to the underwriting queue", "uw", "internal", "low"),
    ("Score claims for possible fraud using claimant health history", "claims", "phi", "high"),
]

INTAKE_SAMPLES = [
    "Adjusters want the model to read uploaded medical bills and pull out treatment dates and amounts for the claim file",
    "Brokers asked for a dark mode on the quote page",
    "Change how the rating service applies retentions for cyber policies",
]
