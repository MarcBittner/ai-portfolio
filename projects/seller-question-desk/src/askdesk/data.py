"""Every account, note and price here is made up."""

ROLES = {
    "smb": {"label": "SMB seller", "segments": ("SMB",), "restricted": False},
    "strategic": {"label": "Strategic seller", "segments": ("Strategic",), "restricted": False},
    "manager": {"label": "Sales manager", "segments": ("SMB", "Strategic"), "restricted": True},
}

COLUMNS = ("id", "name", "segment", "owner", "annual_value", "renews_in_days", "seats", "seats_used", "open_tickets", "discount_floor")

ACCOUNTS = [
    ("fernway", "Fernway Bakeries", "SMB", "Dana Ortiz", 18400, 46, 40, 37, 2, 12),
    ("pinelock", "Pinelock Dental Group", "SMB", "Dana Ortiz", 9600, 131, 25, 11, 0, 15),
    ("copperline", "Copperline Studios", "SMB", "Lee Park", 7200, 22, 15, 15, 1, 10),
    ("vantor", "Vantor Freight Terminals", "Strategic", "Priya Shah", 412000, 88, 900, 610, 4, 22),
    ("oakmere", "Oakmere Health System", "Strategic", "Priya Shah", 655000, 203, 1400, 1290, 1, 18),
    ("brightwell", "Brightwell Utilities", "Strategic", "Sam Reyes", 288000, 35, 620, 402, 3, 25),
]

# (id, account, days ago, kind, text)
NOTES = [
    ("N1", "fernway", 3, "call", "The operations lead said the weekly report takes too long to load and two site managers stopped opening it. She asked whether a fix lands before the renewal date."),
    ("N2", "fernway", 9, "ticket", "Ticket: export to spreadsheet fails for sites with more than 500 rows. A workaround was sent and the customer has not confirmed it."),
    ("N3", "fernway", 24, "call", "Owner wants to add three seats for the new shop opening in spring. Budget is approved for those seats only."),
    ("N4", "pinelock", 6, "call", "Office manager said only the front desk uses the product. Hygienists were never trained and prefer paper."),
    ("N5", "pinelock", 40, "email", "Customer asked for a price on a smaller plan because half the seats sit unused."),
    ("N6", "copperline", 2, "call", "Founder is comparing us with a cheaper competitor and will decide before the renewal. Integrations with their booking tool matter most."),
    ("N7", "copperline", 18, "ticket", "Ticket: booking tool sync drops events after midnight. Engineering has not given a date."),
    ("N8", "vantor", 4, "call", "The regional director raised concerns about sign-in failures at two terminals during the night shift. He called it a risk to the rollout of the remaining 290 seats."),
    ("N9", "vantor", 12, "email", "Procurement asked for a security review and a data processing addendum before any expansion."),
    ("N10", "vantor", 30, "call", "The training sessions went well and supervisors asked for a mobile view. A competitor demonstrated a mobile app to the same team."),
    ("N11", "oakmere", 8, "call", "The chief information officer is pleased with adoption and wants a quarterly review of usage by department."),
    ("N12", "oakmere", 21, "email", "Legal asked where records are stored and how long they are kept."),
    ("N13", "brightwell", 1, "call", "The new vice president has not seen the value yet and asked for proof of hours saved before signing again."),
    ("N14", "brightwell", 15, "ticket", "Ticket: scheduled alerts arrive twice for field crews. Crews have started muting them."),
    ("N15", "brightwell", 33, "call", "Original sponsor left the company. No replacement champion has been named."),
]

MODELS = {
    "small": {"label": "Small model", "in": 0.15, "out": 0.60},
    "medium": {"label": "Medium model", "in": 1.00, "out": 4.00},
    "large": {"label": "Large model", "in": 5.00, "out": 15.00},
}

# (question, the route a person says it needs)
TEST_SET = [
    ("When does this account renew?", "sql"),
    ("How many seats are in use?", "sql"),
    ("What is the annual value?", "sql"),
    ("How many tickets are open?", "sql"),
    ("Who owns this account?", "sql"),
    ("What concerns did they raise?", "notes"),
    ("Summarise the renewal risk", "notes"),
    ("What did they say on the last call?", "notes"),
    ("Is a competitor involved?", "notes"),
    ("Is anyone unhappy there?", "notes"),
    ("Why are seats going unused?", "notes"),
    ("Log a follow-up task on their main concern", "agent"),
    ("Schedule a next step for the renewal", "agent"),
    ("Create a task for the open issue", "agent"),
    ("Update the CRM with what they asked for", "agent"),
    ("Can you chase this one for me?", "agent"),
]

# Invented history, so the targets have something to be judged against.
SOLUTIONS = [
    {"name": "Account lookups", "route": "sql", "target_users": 600, "weekly_users": [210, 390, 520, 660], "uses_per_user": 9, "minutes_saved": 3},
    {"name": "Notes summaries", "route": "notes", "target_users": 500, "weekly_users": [120, 260, 340, 410], "uses_per_user": 4, "minutes_saved": 12},
    {"name": "Follow-up writer", "route": "agent", "target_users": 300, "weekly_users": [40, 70, 66, 61], "uses_per_user": 3, "minutes_saved": 8},
]
