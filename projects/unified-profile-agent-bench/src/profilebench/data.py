"""Invented records from four source systems, plus the knowledge articles the agent may quote."""

# `person` is the ground truth used only to score the match rules; the rules never read it.
# columns: record id, stream, person, first, last, email, phone, postal
RECORDS = [
    ("CRM-101", "CRM contacts", "p1", "Dana", "Whitfield", "dana.whitfield@example.com", "(503) 555-0141", "97201"),
    ("WEB-201", "Web store", "p1", "Dana", "Whitfield", "Dana.Whitfield@Example.com ", "", "97201"),
    ("TEL-301", "Contact center", "p1", "D.", "Whitfield", "", "+1 503 555 0141", "97201"),
    ("CRM-102", "CRM contacts", "p2", "Marcus", "Okafor", "m.okafor@example.com", "503-555-0188", "97214"),
    ("WEB-202", "Web store", "p2", "Marc", "Okafor", "marcus.okafor@example.net", "5035550188", "97214"),
    ("LOY-402", "Loyalty", "p2", "Marcus", "Okafor", "m.okafor@example.com", "", "97214"),
    ("CRM-103", "CRM contacts", "p3", "Priya", "Raman", "priya.raman@example.com", "503-555-0110", "97209"),
    ("WEB-203", "Web store", "p4", "Arjun", "Raman", "arjun.raman@example.com", "503-555-0110", "97209"),
    ("TEL-304", "Contact center", "p4", "Arjun", "Raman", "", "503 555 0110", "97209"),
    ("CRM-105", "CRM contacts", "p5", "Elena", "Sorensen", "elena.s@example.com", "503-555-0172", "97232"),
    ("LOY-405", "Loyalty", "p5", "Elena", "Sorenson", "elena.sorensen@example.net", "", "97232"),
    ("WEB-206", "Web store", "p6", "Tom", "Becker", "family@beckers.example.org", "503-555-0199", "97217"),
    ("LOY-407", "Loyalty", "p7", "Ruth", "Becker", "family@beckers.example.org", "503-555-0123", "97217"),
]

# order id, record id, placed (days ago), total, status, item
ORDERS = [
    ("SO-5001", "WEB-201", 6, 189.00, "Shipped, arriving tomorrow", "rain shell jacket"),
    ("SO-4410", "CRM-101", 74, 320.00, "Delivered", "two-person tent"),
    ("SO-5002", "WEB-202", 12, 640.00, "Delivered", "touring skis"),
    ("SO-4100", "LOY-402", 140, 410.00, "Delivered", "ski boots"),
    ("SO-5003", "CRM-103", 3, 58.00, "Processing", "trail socks"),
    ("SO-5004", "WEB-203", 9, 275.00, "Delivered", "hiking boots"),
    ("SO-5005", "LOY-405", 20, 990.00, "Delivered", "carbon bike wheelset"),
    ("SO-5006", "WEB-206", 4, 130.00, "Shipped", "camp stove"),
    ("SO-5007", "LOY-407", 15, 85.00, "Delivered", "headlamp"),
]

# case id, record id, subject, open
CASES = [
    ("CS-901", "TEL-301", "Zipper sticks on tent door", 1),
    ("CS-902", "CRM-102", "Ski binding adjustment", 1),
    ("CS-903", "TEL-304", "Boot sizing question", 0),
    ("CS-904", "CRM-105", "Wheel arrived out of true", 1),
]

# article id, title, body (the unstructured objects behind the retriever)
ARTICLES = [
    ("KB-1", "Returns and exchanges", """Unused items can be returned within 30 days of delivery for a refund.

Used boots and skis can be exchanged for a different size within 60 days of delivery."""),
    ("KB-2", "Warranty on zippers and seams", """Tents and jackets carry a two year warranty on zippers and seams. A sticking zipper is repaired free of charge.

Send a photo of the zipper with the case so the repair shop can order the right slider."""),
    ("KB-3", "Shipping times", "Ground shipping takes three to five business days. A shipped order cannot change its address."),
    ("KB-4", "Ski binding service", "Binding adjustment is done in store by a certified technician. Book a visit and bring your boots."),
]
