"""Privacy and AI-tool controls, risk rules and a synthetic portfolio of data processing.

Law and framework references are a starter mapping for a first conversation with Legal, not legal advice or an audit result.
"""

REGIONS = {
    "US-CA": "CCPA/CPRA",
    "US-OTHER": "other U.S. state privacy laws",
    "CA": "PIPEDA",
    "EU": "GDPR",
}

CONTROLS = {
    "data_map": {
        "name": "Data map and record of processing, owned and reviewed yearly",
        "nist": "PM-5(1)", "law": "GDPR Art. 30", "ccm": "DSP-05", "iso": "A.5.9",
        "proof": "An inventory row for this system listing data categories, purpose, systems, recipients and regions, with a review date.",
    },
    "retention": {
        "name": "Retention schedule enforced by deletion jobs",
        "nist": "SI-12", "law": "GDPR Art. 5(1)(e); PIPEDA 4.5", "ccm": "DSP-16", "iso": "A.8.10",
        "proof": "A schedule per data category and a deletion job log showing records past retention were removed.",
    },
    "dsar": {
        "name": "Data subject request workflow with identity check and a tracked deadline",
        "nist": "SI-18", "law": "CCPA 1798.105, 1798.130; GDPR Art. 15-17", "ccm": "DSP-11", "iso": "A.5.34",
        "proof": "A test request is received, verified, fulfilled across this system and closed inside the legal window.",
    },
    "pia": {
        "name": "Privacy impact assessment before new processing or a new AI tool",
        "nist": "RA-8", "law": "GDPR Art. 35", "ccm": "DSP-09", "iso": "A.5.34",
        "proof": "A dated assessment linked from the design or intake ticket, with open items owned.",
    },
    "vendor_dpa": {
        "name": "Data processing agreement and published subprocessor list for every vendor that touches personal data",
        "nist": "SA-9, SR-3", "law": "GDPR Art. 28; CCPA 1798.100(d)", "ccm": "DSP-13, DSP-14", "iso": "A.5.19, A.5.20",
        "proof": "Signed agreement on file, subprocessor list captured with the date, and a change-notice clause.",
    },
    "transfer": {
        "name": "Lawful cross-border transfer mechanism and data location record",
        "nist": "SC-7, PT-2", "law": "GDPR Art. 44-46", "ccm": "DSP-10, DSP-19", "iso": "A.5.34",
        "proof": "Standard contractual clauses or an adequacy basis recorded for each flow out of the EU, with the hosting region.",
    },
    "prompt_redaction": {
        "name": "PII and secret redaction before text reaches an AI model",
        "nist": "SI-12(1), SI-10", "law": "GDPR Art. 5(1)(c), 25", "ccm": "DSP-07", "iso": "A.8.11",
        "proof": "A gateway test sends a prompt with an email, an SSN and a card number; the model-side log shows only placeholders.",
    },
    "no_training": {
        "name": "Contract clause that vendor models are not trained on our content",
        "nist": "SA-9, SR-6", "law": "GDPR Art. 5(1)(b), 28(3)", "ccm": "DSP-12", "iso": "A.5.21",
        "proof": "The clause is in the signed terms, or an admin opt-out is set organisation-wide and screenshotted.",
    },
    "least_privilege": {
        "name": "Role-based access to personal data with quarterly review",
        "nist": "AC-3, AC-6", "law": "GDPR Art. 32", "ccm": "IAM-05", "iso": "A.8.3",
        "proof": "Access review export showing who can read personal data here, with removals recorded.",
    },
    "breach_runbook": {
        "name": "Incident and breach notification runbook rehearsed with Legal and Communications",
        "nist": "IR-4, IR-6, IR-8", "law": "GDPR Art. 33-34; PIPEDA s.10.1", "ccm": "SEF-03", "iso": "A.5.24, A.5.26",
        "proof": "A tabletop exercise report within the last year naming the notification decision owner and the clocks by region.",
    },
    "encryption": {
        "name": "Encryption in transit and at rest for personal data",
        "nist": "SC-8, SC-28", "law": "GDPR Art. 32", "ccm": "CEK-03", "iso": "A.8.24",
        "proof": "TLS configuration scan plus the storage encryption setting exported from the cloud account.",
    },
    "access_logging": {
        "name": "Logged access to personal data records with alerting on bulk reads",
        "nist": "AU-2, SI-4", "law": "GDPR Art. 32", "ccm": "LOG-03", "iso": "A.8.15",
        "proof": "A record read by a test user appears in the central log within a minute; a bulk export raises an alert.",
    },
    "training": {
        "name": "Role-based privacy and secure-AI-use training",
        "nist": "AT-3(5)", "law": "GDPR Art. 39(1)(b)", "ccm": "HRS-09", "iso": "A.6.3",
        "proof": "Completion report for the teams that operate this system, within the last twelve months.",
    },
    "agent_guardrails": {
        "name": "Agent tools sandboxed to a named allow-list with a tamper-evident audit log",
        "nist": "AC-6, AU-10", "law": "GDPR Art. 22, 25", "ccm": "AIS-04", "iso": "A.8.2",
        "proof": "A test agent asks for a tool outside its list and is refused; the refusal is in the audit log.",
    },
}

DATA_IMPACT = {"public": 1, "internal": 2, "confidential": 4, "regulated": 5}

RISKS = [
    {"id": "PR-01", "title": "Nobody can say where this personal data lives", "principle": "Accountability", "regime": "GDPR Art. 30",
     "control": "data_map", "likelihood": 3, "when": lambda a: DATA_IMPACT[a["data"]] >= 4},
    {"id": "PR-02", "title": "Personal data kept long after its purpose ended", "principle": "Storage limitation", "regime": "GDPR Art. 5(1)(e); PIPEDA 4.5",
     "control": "retention", "likelihood": 3, "when": lambda a: DATA_IMPACT[a["data"]] >= 4},
    {"id": "PR-03", "title": "Access or deletion request missed past its legal deadline", "principle": "Individual rights", "regime": "CCPA/CPRA; GDPR Art. 12",
     "control": "dsar", "likelihood": 3, "when": lambda a: DATA_IMPACT[a["data"]] >= 4 and a["subjects"] != "employees"},
    {"id": "PR-04", "title": "New processing launched with no privacy impact assessment", "principle": "Privacy by design", "regime": "GDPR Art. 35",
     "control": "pia", "likelihood": 3, "when": lambda a: a["in_design"] or a["ai"]},
    {"id": "PR-05", "title": "Vendor handles personal data with no agreement or subprocessor list", "principle": "Processor control", "regime": "GDPR Art. 28; CCPA 1798.100(d)",
     "control": "vendor_dpa", "likelihood": 4, "when": lambda a: a["vendor"]},
    {"id": "PR-06", "title": "EU personal data leaves the EU with no transfer basis", "principle": "International transfers", "regime": "GDPR Art. 44-46",
     "control": "transfer", "likelihood": 3, "when": lambda a: "EU" in a["regions"] and a["hosting"] != "EU"},
    {"id": "PR-07", "title": "Personal data pasted into AI prompts", "principle": "Data minimisation", "regime": "GDPR Art. 5(1)(c)",
     "control": "prompt_redaction", "likelihood": 4, "when": lambda a: a["ai"]},
    {"id": "PR-08", "title": "AI vendor trains models on our content", "principle": "Purpose limitation", "regime": "GDPR Art. 5(1)(b)",
     "control": "no_training", "likelihood": 3, "when": lambda a: a["ai"] and a["vendor"]},
    {"id": "PR-09", "title": "More staff can read personal data than need to", "principle": "Security of processing", "regime": "GDPR Art. 32",
     "control": "least_privilege", "likelihood": 3, "when": lambda a: a["users"] >= 50 and DATA_IMPACT[a["data"]] >= 4},
    {"id": "PR-10", "title": "A breach is found but notification clocks are missed", "principle": "Breach notification", "regime": "GDPR Art. 33; PIPEDA s.10.1",
     "control": "breach_runbook", "likelihood": 2, "when": lambda a: DATA_IMPACT[a["data"]] >= 4},
    {"id": "PR-11", "title": "Personal data readable by anyone who reaches the store", "principle": "Security of processing", "regime": "GDPR Art. 32",
     "control": "encryption", "likelihood": 2, "when": lambda a: DATA_IMPACT[a["data"]] >= 4},
    {"id": "PR-12", "title": "No record of who viewed or exported personal data", "principle": "Accountability", "regime": "GDPR Art. 5(2)",
     "control": "access_logging", "likelihood": 3, "when": lambda a: DATA_IMPACT[a["data"]] >= 4},
    {"id": "PR-13", "title": "Staff handle personal data without role training", "principle": "Accountability", "regime": "GDPR Art. 39(1)(b)",
     "control": "training", "likelihood": 2, "when": lambda a: DATA_IMPACT[a["data"]] >= 2},
    {"id": "PR-14", "title": "An AI agent acts beyond its remit with personal data in reach", "principle": "Automated processing", "regime": "GDPR Art. 22",
     "control": "agent_guardrails", "likelihood": 3, "when": lambda a: a["agentic"]},
]

APPS = [
    {"id": "agent-onboarding", "name": "Agent onboarding and licensing", "kind": "platform", "owner": "Agent services", "hosting": "US",
     "data": "regulated", "subjects": "agents", "regions": ["US-CA", "US-OTHER", "CA"], "users": 120, "internet": True,
     "vendor": False, "ai": False, "agentic": False, "in_design": False, "criticality": 4,
     "controls": ["encryption", "access_logging"],
     "blurb": "New agents upload identity documents, licence numbers and tax details. Staff review and approve them."},
    {"id": "transaction-platform", "name": "Transaction management platform", "kind": "platform", "owner": "Transactions", "hosting": "US",
     "data": "regulated", "subjects": "consumers", "regions": ["US-CA", "US-OTHER", "CA", "EU"], "users": 900, "internet": True,
     "vendor": False, "ai": False, "agentic": False, "in_design": False, "criticality": 5,
     "controls": ["encryption", "access_logging", "least_privilege", "data_map"],
     "blurb": "Buyer and seller financial documents, offers and closing files for deals in the U.S., Canada and the EU."},
    {"id": "agent-assistant", "name": "Agent AI assistant", "kind": "ai-tool", "owner": "AI governance", "hosting": "US",
     "data": "confidential", "subjects": "consumers", "regions": ["US-CA", "US-OTHER", "CA"], "users": 4000, "internet": True,
     "vendor": True, "ai": True, "agentic": True, "in_design": True, "criticality": 4,
     "controls": ["vendor_dpa"],
     "blurb": "Chat assistant that answers agents' questions over transaction documents and drafts client messages, calling tools on the agent's behalf."},
    {"id": "call-transcriber", "name": "Call transcription AI tool", "kind": "ai-tool", "owner": "Agent services", "hosting": "US",
     "data": "confidential", "subjects": "consumers", "regions": ["US-CA", "CA", "EU"], "users": 300, "internet": True,
     "vendor": True, "ai": True, "agentic": False, "in_design": True, "criticality": 3,
     "controls": ["encryption"],
     "blurb": "A vendor tool requested by agent support to record, transcribe and summarise calls with clients."},
    {"id": "lead-crm", "name": "Marketing lead CRM", "kind": "platform", "owner": "Marketing", "hosting": "EU",
     "data": "confidential", "subjects": "consumers", "regions": ["US-CA", "CA", "EU"], "users": 60, "internet": True,
     "vendor": True, "ai": False, "agentic": False, "in_design": False, "criticality": 3,
     "controls": ["vendor_dpa", "dsar", "data_map", "retention", "encryption", "access_logging", "least_privilege"],
     "blurb": "Prospective client contact details and campaign history, hosted by a vendor in the EU."},
    {"id": "intranet-wiki", "name": "Internal knowledge wiki", "kind": "platform", "owner": "IT", "hosting": "US",
     "data": "internal", "subjects": "employees", "regions": ["US-OTHER"], "users": 2000, "internet": False,
     "vendor": False, "ai": False, "agentic": False, "in_design": False, "criticality": 1,
     "controls": ["training"],
     "blurb": "How-to pages and team notes. No client data, no sign-in beyond the company identity provider."},
]
BY_APP = {a["id"]: a for a in APPS}
BY_RISK = {r["id"]: r for r in RISKS}
