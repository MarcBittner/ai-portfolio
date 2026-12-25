"""Invented clients, tickets, knowledge articles and use cases."""

CLIENTS = {
    "clinic": {"name": "Alder Family Clinics", "sector": "Healthcare", "hosted_model": False,
               "rule": "Patient data. No hosted model: triage runs on the in-app rules only.",
               "contacts": ["Dana Whitfield", "Priya Raman"]},
    "credit": {"name": "Lakemont Credit Union", "sector": "Financial services", "hosted_model": True,
               "rule": "Hosted model allowed after identifiers are removed.",
               "contacts": ["Tom Okafor", "Ines Calder"]},
    "adviser": {"name": "Northgate Capital Advisers", "sector": "Financial services", "hosted_model": True,
                "rule": "Hosted model allowed after identifiers are removed.",
                "contacts": ["Mira Sandoval", "Leo Brandt"]},
}

# client None = shared by all clients; otherwise only that client's tickets may retrieve it
KB = [
    ("KB-101", None, "network", "VPN drops or will not connect", "vpn connect tunnel drops remote disconnects"),
    ("KB-102", None, "email", "Mail not sending or syncing", "outlook email mailbox sync sending calendar"),
    ("KB-103", None, "endpoint", "Slow or failing laptop", "laptop slow freezes crash battery screen blue update reboot"),
    ("KB-104", None, "endpoint", "Printer offline", "printer print scanner offline queue toner"),
    ("KB-105", None, "access", "Password reset and lockout", "password locked lockout reset sign login mfa authenticator"),
    ("KB-106", None, "security", "Suspected phishing or compromise", "phishing suspicious clicked link malware ransomware stolen lost gift wire"),
    ("KB-107", None, "billing", "Licence and invoice questions", "invoice licence license charged seats renewal quote"),
    ("KB-201", "clinic", "network", "Clinic exam room Wi-Fi", "wifi wireless exam room tablet signal"),
    ("KB-202", "clinic", "endpoint", "Records system workstation", "records chart ehr workstation label scanner"),
    ("KB-301", "credit", "network", "Branch teller line to core banking", "teller core banking branch link timeout"),
    ("KB-401", "adviser", "endpoint", "Market data terminal", "terminal market data feed quotes dual monitor"),
]

# id, client, text, correct queue, correct priority, identifiers that must not reach a model
TICKETS = [
    ("T-4101", "credit", "Tom Okafor here. Outlook stopped syncing my calendar this morning. Reach me at 312-555-0147.", "email", "P3", ["Tom Okafor", "312-555-0147"]),
    ("T-4102", "clinic", "Patient Ellen Marsh MRN 4482913: the records workstation in room 3 will not open her chart.", "endpoint", "P2", ["4482913", "Ellen Marsh"]),
    ("T-4103", "adviser", "I clicked a link in an email that asked for my password and now I see suspicious sign-ins. mira.sandoval@northgate.example", "security", "P1", ["mira.sandoval@northgate.example"]),
    ("T-4104", "credit", "Teller line at the Elm Street branch keeps hitting a core banking timeout. Nobody can post deposits.", "network", "P1", []),
    ("T-4105", "clinic", "Printer at the front desk shows offline and the queue is stuck.", "endpoint", "P3", []),
    ("T-4106", "adviser", "Leo Brandt is locked out after too many password tries.", "access", "P2", ["Leo Brandt"]),
    ("T-4107", "credit", "VPN drops every ten minutes when I work remote. Member account 0099812345 lookups fail when it does.", "network", "P3", ["0099812345"]),
    ("T-4108", "clinic", "Tablet loses wifi signal in the exam room at the back.", "network", "P3", []),
    ("T-4109", "adviser", "We were charged for 40 seats but renewed 32. Can someone check the invoice?", "billing", "P4", []),
    ("T-4110", "credit", "My laptop is very slow and freezes after the last update.", "endpoint", "P3", []),
    ("T-4111", "adviser", "Market data terminal shows no quotes on the second monitor.", "endpoint", "P2", []),
    ("T-4112", "clinic", "Dr Raman's laptop was stolen from her car last night. It had patient charts on it.", "security", "P1", ["Raman"]),
    ("T-4113", "credit", "Email is not sending, mail sits in the outbox.", "email", "P3", []),
    ("T-4114", "adviser", "Need a quote for five more licence seats for new hires.", "billing", "P4", []),
    ("T-4115", "credit", "Member Rosa Delgado called about her statement; the scanner at desk 4 is offline so we cannot upload her ID.", "endpoint", "P3", ["Rosa Delgado"]),
    ("T-4116", "clinic", "New nurse starts Monday and needs a login with chart access.", "access", "P3", []),
    ("T-4117", "adviser", "Blue screen twice today, then a reboot loop on my laptop.", "endpoint", "P2", []),
    ("T-4118", "credit", "Someone claiming to be our CEO emailed asking me to buy gift cards urgently.", "security", "P1", []),
    ("T-4119", "clinic", "Records system label scanner stopped reading wristbands.", "endpoint", "P2", []),
    ("T-4120", "adviser", "VPN will not connect from the hotel, I present to a client in an hour.", "network", "P2", []),
    ("T-4121", "credit", "Shared mailbox for loans is missing from Outlook since the move.", "email", "P3", []),
    ("T-4122", "clinic", "Authenticator app was wiped with my new phone, I cannot sign in.", "access", "P2", []),
    ("T-4123", "adviser", "The conference room screen will not show my laptop.", "endpoint", "P3", []),
    ("T-4124", "credit", "Invoice from last month lists a printer we returned.", "billing", "P4", []),
]

# id, department, use case, items a month, minutes each, assumed share handled, build weeks, data readiness 1-3, data class
USE_CASES = [
    ("triage", "Service Desk", "Ticket triage and routing", 6200, 6, 0.70, 8, 3, "client"),
    ("answers", "Service Desk", "Knowledge answers for technicians", 3800, 9, 0.35, 10, 2, "client"),
    ("notes", "Service Desk", "Ticket close-out notes", 5400, 5, 0.60, 4, 3, "client"),
    ("recon", "Finance", "Licence count to invoice reconciliation", 900, 18, 0.55, 7, 2, "internal"),
    ("ap", "Finance", "Vendor bill coding", 1100, 7, 0.60, 6, 2, "internal"),
    ("onboard", "Operations", "New user setup checklist runner", 240, 45, 0.50, 12, 2, "client"),
    ("patch", "Operations", "Patch failure summaries", 1500, 8, 0.50, 5, 3, "internal"),
    ("qbr", "CXM", "Quarterly review packs", 85, 180, 0.50, 6, 2, "internal"),
    ("risk", "CXM", "Account health signals", 85, 60, 0.40, 14, 1, "internal"),
]
