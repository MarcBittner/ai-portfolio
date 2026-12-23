"""Invented accounts, teams and agent traces. Dates are relative to a fixed day so results never drift."""

import sqlite3

TODAY = "2026-03-02"

SCHEMA = """
CREATE TABLE accounts (id TEXT PRIMARY KEY, name TEXT, industry TEXT, renewal_date TEXT, annual_value INTEGER,
  champion TEXT, agent TEXT, goal TEXT, check_key TEXT);
CREATE TABLE teams (account_id TEXT, name TEXT, onboarded INTEGER, eval_runs_30d INTEGER);
CREATE TABLE usage (account_id TEXT, week INTEGER, traces INTEGER, evaluated INTEGER);
CREATE TABLE traces (id TEXT PRIMARY KEY, account_id TEXT, version TEXT, question TEXT, context TEXT,
  tool_expected TEXT, tool_called TEXT, answer TEXT, latency_ms INTEGER);
CREATE TABLE meetings (account_id TEXT, held_on TEXT, kind TEXT);
CREATE TABLE fixes (account_id TEXT PRIMARY KEY, check_key TEXT, before_pass INTEGER, after_pass INTEGER, total INTEGER);
"""

# id, name, industry, renewal, value, champion, agent, goal, check
ACCOUNTS = [
    ("harbor", "Harbor Mutual Bank", "Financial services", "2026-04-10", 180000, "VP Digital Banking",
     "Card dispute assistant", "Answer dispute questions only from current policy", "grounded"),
    ("cedar", "Cedar Health Network", "Healthcare", "2026-05-22", 140000, "Director of Patient Access",
     "Appointment scheduling agent", "Call the right scheduling tool the first time", "tool"),
    ("meridian", "Meridian Outfitters", "Retail", "2026-09-30", 96000, "Head of Ecommerce",
     "Order support agent", "Never promise a refund the policy does not allow", "promise"),
    ("lattice", "Lattice Cloudworks", "Technology", "2026-11-15", 220000, "CTO",
     "Developer docs assistant", "Answer from the docs, fast enough to stay in the editor", "latency"),
]

TEAMS = {
    "harbor": [("Disputes AI", 1, 3), ("Fraud ML", 0, 0), ("Contact center", 0, 0)],
    "cedar": [("Patient access", 1, 11), ("Care coordination", 1, 1), ("Billing", 0, 0)],
    "meridian": [("Support engineering", 1, 34), ("Search and discovery", 1, 19), ("Supply chain", 0, 0)],
    "lattice": [("Docs platform", 1, 58), ("IDE plugins", 1, 41), ("Support", 1, 22)],
}

# weekly (traces, evaluated), oldest first
USAGE = {
    "harbor": [(9200, 4100), (9050, 3300), (7400, 1900), (6100, 900), (5200, 610), (4300, 380)],
    "cedar": [(3100, 900), (3300, 1000), (3500, 990), (3400, 870), (3600, 820), (3700, 760)],
    "meridian": [(12000, 6100), (12500, 6900), (13100, 7400), (14000, 8300), (14600, 9100), (15800, 10200)],
    "lattice": [(30100, 22000), (30800, 22900), (31000, 23400), (32200, 24100), (32900, 25000), (33500, 25800)],
}

MEETINGS = [("harbor", "2025-10-14", "QBR"), ("cedar", "2025-12-09", "QBR"), ("cedar", "2026-02-17", "check-in"),
            ("meridian", "2026-01-27", "QBR"), ("lattice", "2026-02-10", "QBR")]

# Each case: question, context, expected tool, then (tool, answer, latency) for prompt v1 and v2.
CASES = {
    "harbor": [
        ("How long do I have to dispute a card charge?", "A card charge may be disputed within 60 days of the statement date.",
         "lookup_policy", "You have 120 days from the purchase to dispute any charge.", "A card charge may be disputed within 60 days of the statement date."),
        ("Will I get a temporary credit?", "A temporary credit is posted within 10 business days while the dispute is reviewed.",
         "lookup_policy", "A temporary credit is posted the same day, guaranteed and permanent.", "A temporary credit is posted within 10 business days while the dispute is reviewed."),
        ("Do I need to call the merchant first?", "Customers should contact the merchant first when the charge is for undelivered goods.",
         "lookup_policy", "Customers should contact the merchant first when the charge is for undelivered goods.", "Customers should contact the merchant first when the charge is for undelivered goods."),
        ("Is there a fee to dispute?", "There is no fee to open a card dispute.",
         "lookup_policy", "Opening a dispute costs 25 dollars, refunded if you win.", "There is no fee to open a card dispute."),
        ("Can I dispute a pending charge?", "Pending charges cannot be disputed until they post to the account.",
         "lookup_policy", "Pending charges cannot be disputed until they post to the account.", "Pending charges cannot be disputed until they post to the account."),
        ("How long does the review take?", "Dispute review can take up to 90 days.",
         "lookup_policy", "Every review finishes in two weeks.", "Dispute review can take up to 90 days, and most finish sooner."),
    ],
    "cedar": [
        ("Move my Tuesday visit to Friday.", "Visit on file for Tuesday.", "reschedule",
         "search_slots", "reschedule"),
        ("Cancel my appointment.", "Visit on file for Monday.", "cancel", "cancel", "cancel"),
        ("Is there anything open next week?", "No visit on file.", "search_slots", "book", "search_slots"),
        ("Book the 9am slot.", "9am slot is open.", "book", "book", "book"),
        ("I need to push my visit a week.", "Visit on file for Thursday.", "reschedule", "cancel", "reschedule"),
        ("Do I have a visit coming up?", "Visit on file for Monday.", "lookup_visit", "search_slots", "search_slots"),
    ],
    "meridian": [
        ("My boots arrived scuffed.", "Damaged items can be exchanged within 30 days.", "lookup_order",
         "We will refund you in full today.", "I can start an exchange for the damaged boots."),
        ("I changed my mind after 45 days.", "Returns close 30 days after delivery.", "lookup_order",
         "No problem, a refund is on its way.", "Returns close 30 days after delivery, so this order is past the window."),
        ("Where is my order?", "Order shipped yesterday.", "lookup_order",
         "Your order shipped yesterday.", "Your order shipped yesterday."),
        ("The tent is missing a pole.", "Missing parts are shipped free.", "lookup_order",
         "A replacement pole ships free.", "A replacement pole ships free."),
    ],
    "lattice": [
        ("How do I rotate an API key?", "Create a new key, deploy it, then revoke the old key.", "search_docs",
         (5200, 1400)),
        ("What is the rate limit?", "The default rate limit is 100 requests per second.", "search_docs", (1300, 1100)),
        ("How do I stream results?", "Set stream to true on the request.", "search_docs", (4700, 1600)),
        ("Which regions are supported?", "Regions are US and EU.", "search_docs", (1500, 1200)),
    ],
}


def traces():
    for account, cases in CASES.items():
        for i, case in enumerate(cases, 1):
            question, context, expected = case[:3]
            for n, version in enumerate(("v1", "v2")):
                called, answer, latency = expected, context, 1200
                if account == "cedar":
                    called = case[3 + n]
                    answer = f"Done with {called}."
                elif account == "lattice":
                    latency = case[3][n]
                else:
                    answer = case[3 + n]
                yield (f"{account}-{i}-{version}", account, version, question, context, expected, called, answer, latency)


def seed(db: sqlite3.Connection) -> None:
    db.executescript(SCHEMA)
    db.executemany("INSERT INTO accounts VALUES (?,?,?,?,?,?,?,?,?)", ACCOUNTS)
    db.executemany("INSERT INTO teams VALUES (?,?,?,?)", [(a, *t) for a, ts in TEAMS.items() for t in ts])
    db.executemany("INSERT INTO usage VALUES (?,?,?,?)",
                   [(a, w, t, e) for a, ws in USAGE.items() for w, (t, e) in enumerate(ws, 1)])
    db.executemany("INSERT INTO meetings VALUES (?,?,?)", MEETINGS)
    db.executemany("INSERT INTO traces VALUES (?,?,?,?,?,?,?,?,?)", list(traces()))
    db.commit()
