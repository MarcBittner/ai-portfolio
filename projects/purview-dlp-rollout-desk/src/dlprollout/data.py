"""Invented audit-mode telemetry: fourteen days of policy matches, each with the reviewed verdict."""

import random

DAYS = 14

CHANNELS = [
    {"id": "usb", "name": "USB and removable media", "risk": 3},
    {"id": "webmail", "name": "Personal email", "risk": 3},
    {"id": "mail", "name": "Company email (mail gateway)", "risk": 2},
    {"id": "cloud", "name": "Unmanaged cloud storage", "risk": 3},
    {"id": "ai", "name": "Public AI tools", "risk": 3},
    {"id": "agent", "name": "Copilot and agents", "risk": 2},
    {"id": "saas", "name": "SaaS and SharePoint sharing", "risk": 2},
    {"id": "print", "name": "Printing", "risk": 1},
    {"id": "retention", "name": "Retention and disposal", "risk": 2},
]

POLICIES = [
    {
        "id": "evidence-usb", "name": "Case evidence to removable media", "channel": "usb",
        "sit": "Case Evidence Identifier", "custom": True, "workload": "endpoint",
        "owner": "Forensics Lab lead",
        "exceptions": [
            {"id": "lab-encrypted", "label": "Lab transfer to an encrypted, issued drive"},
            {"id": "training", "label": "Training images with synthetic case numbers"},
        ],
    },
    {
        "id": "source-cloud", "name": "Source code to unmanaged cloud storage", "channel": "cloud",
        "sit": "Source Code", "custom": True, "workload": "endpoint",
        "owner": "Engineering director",
        "exceptions": [
            {"id": "open-source", "label": "Published open-source repositories"},
            {"id": "sample", "label": "Vendor sample projects"},
        ],
    },
    {
        "id": "pii-mail", "name": "National ID numbers in outbound email", "channel": "mail",
        "sit": "U.S. Social Security Number (SSN)", "custom": False, "workload": "exchange",
        "owner": "HR operations lead",
        "exceptions": [
            {"id": "payroll", "label": "Payroll provider domain over enforced TLS"},
            {"id": "test-data", "label": "Product test fixtures"},
        ],
    },
    {
        "id": "secrets-ai", "name": "Secrets and case data pasted into AI tools", "channel": "ai",
        "sit": "Credential or Case Identifier", "custom": True, "workload": "endpoint",
        "owner": "Security architecture lead",
        "exceptions": [
            {"id": "approved-ai", "label": "The company-approved AI tenant"},
            {"id": "dummy-keys", "label": "Placeholder keys from documentation"},
        ],
    },
    {
        "id": "cards-share", "name": "Payment card numbers shared by link", "channel": "saas",
        "sit": "Credit Card Number", "custom": False, "workload": "sharepoint",
        "owner": "Finance controller",
        "exceptions": [
            {"id": "test-cards", "label": "Published test card numbers"},
            {"id": "finance-audit", "label": "Finance audit site with named guests"},
        ],
    },
]

DEPTS = ["Forensics Lab", "Engineering", "Support", "Sales", "Finance", "Legal"]

# policy -> (leak stories, legitimate stories); a legitimate story may name the exception that covers it
STORIES = {
    "evidence-usb": (
        [("Case export copied to a personal USB stick", "Support", (2, 14), (75, 95), 14),
         ("Evidence list saved to an unknown drive before resigning", "Forensics Lab", (8, 30), (85, 95), 6),
         ("One case file copied to a phone over USB", "Sales", (1, 2), (85, 95), 3)],
        [("Lab transfer to an issued encrypted drive", "Forensics Lab", (5, 40), (85, 95), 26, "lab-encrypted"),
         ("Course material with made-up case numbers", "Support", (3, 25), (75, 85), 17, "training"),
         ("A ticket number that looks like a case number", "Engineering", (1, 1), (65, 75), 22, None),
         ("Court disclosure copy handed to outside counsel", "Legal", (2, 6), (85, 95), 2, None)],
    ),
    "source-cloud": (
        [("Private module synced to a personal cloud folder", "Engineering", (3, 20), (75, 95), 11),
         ("Build scripts uploaded from a contractor laptop", "Engineering", (2, 9), (75, 85), 6)],
        [("Public repository archive uploaded", "Engineering", (5, 40), (85, 95), 19, "open-source"),
         ("Vendor sample project shared with a partner", "Sales", (2, 8), (75, 85), 8, "sample"),
         ("Spreadsheet formulas read as code", "Finance", (1, 2), (65, 75), 18, None),
         ("Code escrow deposit required by a contract", "Legal", (4, 12), (85, 95), 2, None)],
    ),
    "pii-mail": (
        [("Employee list with ID numbers sent to a personal address", "Finance", (10, 60), (85, 95), 3),
         ("One ID number forwarded to the wrong outside contact", "Support", (1, 3), (85, 95), 7)],
        [("Monthly file to the payroll provider", "Finance", (20, 90), (85, 95), 12, "payroll"),
         ("Test fixture attached to a bug report", "Engineering", (4, 30), (75, 85), 15, "test-data"),
         ("Order number shaped like an ID number", "Sales", (1, 1), (65, 75), 34, None),
         ("A customer asking about their own record", "Support", (1, 2), (85, 95), 2, None)],
    ),
    "secrets-ai": (
        [("Live access key pasted into a public chatbot", "Engineering", (1, 3), (85, 95), 13),
         ("Customer case notes pasted to summarise", "Support", (2, 12), (75, 95), 17),
         ("Contract with case references pasted to redraft", "Legal", (2, 6), (75, 85), 4)],
        [("Same notes sent to the approved AI tenant", "Support", (2, 12), (75, 95), 24, "approved-ai"),
         ("Example key from vendor documentation", "Engineering", (1, 2), (75, 85), 21, "dummy-keys"),
         ("A long random string that is not a key", "Engineering", (1, 1), (65, 75), 29, None),
         ("Redacted case notes with the reference left in", "Support", (2, 4), (85, 95), 2, None)],
    ),
    "cards-share": (
        [("Card list in a file shared to anyone with the link", "Sales", (3, 25), (85, 95), 5),
         ("One customer card in a support attachment", "Support", (1, 1), (85, 95), 6)],
        [("Test card numbers in a QA sheet", "Engineering", (4, 20), (85, 95), 23, "test-cards"),
         ("Statements on the finance audit site", "Finance", (6, 40), (85, 95), 9, "finance-audit"),
         ("Serial numbers that pass the card checksum", "Support", (1, 2), (65, 75), 14, None),
         ("A refund list sent to the card processor", "Finance", (3, 8), (85, 95), 2, None)],
    ),
}

CONFIDENCE_LEVELS = (65, 75, 85)


def _events() -> list[dict]:
    rng = random.Random(1224)
    out = []
    for pid, (leaks, legit) in STORIES.items():
        rows = [(s[0], s[1], s[2], s[3], s[4], True, None) for s in leaks]
        rows += [(s[0], s[1], s[2], s[3], s[4], False, s[5]) for s in legit]
        for story, dept, count, conf, n, leak, exception in rows:
            for _ in range(n):
                out.append({
                    "id": f"E{len(out) + 1:04d}", "policy": pid, "story": story, "dept": dept,
                    "user": f"{dept.split()[0].lower()}-{rng.randint(1, 14):02d}",
                    "day": rng.randint(1, DAYS), "count": rng.randint(*count),
                    "confidence": rng.choice([c for c in CONFIDENCE_LEVELS if conf[0] <= c <= conf[1]]),
                    "leak": leak, "exception": exception,
                })
    return out


EVENTS = _events()
