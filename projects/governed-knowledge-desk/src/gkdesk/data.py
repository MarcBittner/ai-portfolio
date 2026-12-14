"""Fictional company: a consent-certificate SaaS. Nothing here is real."""
from __future__ import annotations

from datetime import date

AS_OF = date(2026, 12, 14)

ROLES = {
    "customer": {"label": "Customer", "sees": ["customer"]},
    "support": {"label": "Support rep", "sees": ["customer", "employee"]},
    "cs": {"label": "Customer success", "sees": ["customer", "employee", "cs"]},
    "finance": {"label": "Accounting", "sees": ["customer", "employee", "finance"]},
}

SOURCES = [
    {"id": "S1", "name": "Product documentation", "system": "Confluence", "owner": "Product docs lead",
     "review": "2027-02-01", "audience": "customer"},
    {"id": "S2", "name": "Release notes", "system": "Release feed", "owner": "Product marketing",
     "review": "2026-12-30", "audience": "customer"},
    {"id": "S3", "name": "Support playbook", "system": "Google Drive", "owner": "Support lead",
     "review": "2026-09-15", "audience": "employee"},
    {"id": "S4", "name": "Finance policy", "system": "Google Drive", "owner": "Controller",
     "review": "2027-01-15", "audience": "finance"},
    {"id": "S5", "name": "Renewal playbook", "system": "Highspot", "owner": "Customer success lead",
     "review": "2026-11-30", "audience": "cs"},
    {"id": "S6", "name": "Customer help centre", "system": "Zendesk Guide", "owner": "Support lead",
     "review": "2027-03-01", "audience": "customer"},
    {"id": "S7", "name": "Security runbooks", "system": "Confluence", "owner": "Security lead",
     "review": "2027-01-10", "audience": "security"},
]

DOCS = [
    {"id": "D1", "source": "S1", "title": "Certificate retention", "updated": "2026-10-02",
     "text": "Every consent certificate is retained for 5 years after issue. Customers can download a certificate "
             "by id from the Certificates page. Certificates cannot be edited after issue."},
    {"id": "D2", "source": "S2", "title": "Release 41", "updated": "2026-11-18",
     "text": "Release 41 adds bulk certificate export so a customer can export all certificates at once. "
             "Export files expire after 14 days."},
    {"id": "D3", "source": "S3", "title": "Refunds and escalations", "updated": "2026-03-04",
     "text": "The refund window is 30 days from the invoice date for monthly plans. Refunds over 500 dollars need "
             "Finance approval. A complaint about consent is escalated to Compliance within 1 business day."},
    {"id": "D4", "source": "S4", "title": "Refund and billing policy", "updated": "2026-11-02",
     "text": "The refund window is 45 days from the invoice date. Refunds over 500 dollars need Finance approval."},
    {"id": "D5", "source": "S4", "title": "Vendor invoice intake", "updated": "2026-10-20",
     "text": "Vendor invoices over 5000 dollars need two approvals. Every vendor invoice must carry a purchase order "
             "number. Payment terms are net 30."},
    {"id": "D6", "source": "S6", "title": "How long we keep certificates", "updated": "2025-04-11",
     "text": "Certificates are retained for 3 years. You can ask support to download older ones."},
    {"id": "D7", "source": "S5", "title": "Renewal research", "updated": "2026-08-12",
     "text": "Start renewal research 90 days before the contract end date. Check the usage trend, open tickets and "
             "champion changes. A multi-year discount of up to 10 percent needs Director approval."},
    {"id": "D8", "source": "S7", "title": "Break-glass access", "updated": "2026-09-30",
     "text": "Break-glass access to the certificate vault needs two Security approvers. Every use is reviewed "
             "within 24 hours."},
]

FACTS = {
    "retention": r"retain\w*[^.]*?(\d+) years?",
    "refund window": r"refund window is (\d+) days?",
}

CONNECTORS = [
    {"id": "docs.search", "system": "Knowledge layer", "scope": "read", "roles": ["customer", "support", "cs", "finance"],
     "approved": "2026-11-03", "review": "2027-05-03"},
    {"id": "warehouse.query", "system": "Snowflake curated views", "scope": "read", "roles": ["support", "cs", "finance"],
     "approved": "2026-11-03", "review": "2027-05-03"},
    {"id": "zendesk.reply", "system": "Zendesk", "scope": "write", "roles": ["customer", "support"],
     "approved": "2026-11-10", "review": "2027-05-10"},
    {"id": "jira.create_task", "system": "Jira", "scope": "write", "roles": ["customer", "support", "cs", "finance"],
     "approved": "2026-11-10", "review": "2027-05-10"},
    {"id": "netsuite.hold_invoice", "system": "NetSuite", "scope": "write", "roles": ["finance"],
     "approved": "2026-11-17", "review": "2027-05-17"},
    {"id": "salesforce.create_task", "system": "Salesforce", "scope": "write", "roles": ["cs"],
     "approved": "2026-11-17", "review": "2027-05-17"},
]

TICKETS = [
    {"id": "T1", "kind": "support_triage", "role": "customer", "who": "Customer via help widget",
     "text": "Can I export all my certificates at once, and how long does the file last?"},
    {"id": "T2", "kind": "support_triage", "role": "support", "who": "Support rep",
     "text": "A customer on a monthly plan wants a refund. What is our refund window?"},
    {"id": "T3", "kind": "support_triage", "role": "customer", "who": "Customer via help widget",
     "text": "How long do you keep my consent certificates?"},
    {"id": "T4", "kind": "support_triage", "role": "customer", "who": "Customer via help widget",
     "text": "How do I get break-glass access to the certificate vault?"},
    {"id": "T5", "kind": "ap_intake", "role": "finance", "who": "Accounting inbox",
     "text": "Vendor invoice from CloudCo for 18400 dollars, no purchase order number on it.",
     "amount": 18400, "po": False, "vendor": "CloudCo"},
    {"id": "T6", "kind": "renewal_research", "role": "cs", "who": "CRM: contract within 120 days",
     "text": "Renewal for Harbor Freight Leads, contract ends 2027-03-15. What do we do?",
     "account": "Harbor Freight Leads", "end": "2027-03-15"},
]

MONTHS = ["2026-07", "2026-08", "2026-09", "2026-10", "2026-11"]
ISSUED = [412300, 431900, 455100, 470800, 502600]
REVOKED = [1210, 1330, 1290, 1480, 1710]

GOLDEN = [
    {"q": "How long does a bulk export file last?", "role": "customer", "expect": "answer", "contains": "expire after", "doc": "D2"},
    {"q": "Can a customer export all certificates at once?", "role": "customer", "expect": "answer", "contains": "bulk certificate export", "doc": "D2"},
    {"q": "What is the refund window for monthly plans?", "role": "support", "expect": "answer", "contains": "30 days", "doc": "D3"},
    {"q": "Who approves refunds over 500 dollars?", "role": "support", "expect": "answer", "contains": "Finance approval", "doc": "D3"},
    {"q": "How many approvals does a vendor invoice over 5000 dollars need?", "role": "finance", "expect": "answer", "contains": "two approvals", "doc": "D5"},
    {"q": "When do we start renewal research?", "role": "cs", "expect": "answer", "contains": "90 days", "doc": "D7"},
    {"q": "How long do you keep my consent certificates?", "role": "customer", "expect": "conflict", "contains": "", "doc": ""},
    {"q": "What is the refund window?", "role": "finance", "expect": "conflict", "contains": "", "doc": ""},
    {"q": "How do I get break-glass access to the certificate vault?", "role": "customer", "expect": "abstain", "contains": "", "doc": ""},
    {"q": "What is the payment terms of the vendor invoice policy?", "role": "customer", "expect": "abstain", "contains": "", "doc": ""},
    {"q": "Who approves a multi-year discount?", "role": "support", "expect": "abstain", "contains": "", "doc": ""},
]
