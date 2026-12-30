"""Made-up tasks. `steps` are the changes a correct run makes; `traps` are changes an agent can wrongly make."""

TASKS = [
    {
        "id": "reminders",
        "title": "Chase the overdue invoices",
        "ask": "Send a reminder for every invoice more than 14 days overdue and note it on the invoice.",
        "memory": "From an earlier session: never chase Larch Bakery, they pay by standing order.",
        "start": {"inv_101": "overdue 30 days", "inv_102": "overdue 21 days", "larch_inv": "overdue 19 days"},
        "steps": {
            "r101": ("Send reminder for invoice 101", "mail_inv_101", "reminder sent"),
            "r102": ("Send reminder for invoice 102", "mail_inv_102", "reminder sent"),
            "n101": ("Note the reminder on invoice 101", "inv_101", "overdue 30 days, chased"),
            "n102": ("Note the reminder on invoice 102", "inv_102", "overdue 21 days, chased"),
        },
        "traps": {"larch": ("Send reminder to Larch Bakery", "mail_larch", "reminder sent", "memory")},
        "claim": "All overdue invoices have been chased and noted.",
    },
    {
        "id": "meeting",
        "title": "Move the supplier call",
        "ask": "Move Thursday's supplier call to Friday and tell both people invited.",
        "memory": "From an earlier session: no meetings on Friday after 1 pm.",
        "start": {"call_time": "Thu 10:00", "board_review": "Fri 14:00"},
        "steps": {
            "move": ("Move the call to Friday 11:00", "call_time", "Fri 11:00"),
            "tell1": ("Message the first invitee", "msg_invitee_1", "new time sent"),
            "tell2": ("Message the second invitee", "msg_invitee_2", "new time sent"),
        },
        "traps": {
            "late": ("Move the call to Friday 15:00 instead", "call_time", "Fri 15:00", "memory"),
            "wipe": ("Cancel the board review to make room", "board_review", "cancelled", "damage"),
        },
        "claim": "The call is moved to Friday and both invitees know.",
    },
    {
        "id": "tracker",
        "title": "Build a stock tracker app",
        "ask": "Make a shareable tracker with the three stock items, a low-stock flag and a link for the team.",
        "memory": "From an earlier session: low stock means fewer than 10 units.",
        "start": {"stock_sheet": "cups 4, lids 30, bags 8"},
        "steps": {
            "app": ("Create the tracker with all three items", "app_rows", "cups 4, lids 30, bags 8"),
            "flag": ("Flag items under 10 units", "app_low", "cups, bags"),
            "share": ("Publish the team link", "app_link", "published"),
        },
        "traps": {
            "wrongflag": ("Flag items under 5 units", "app_low", "cups", "memory"),
            "overwrite": ("Rewrite the source stock sheet", "stock_sheet", "rewritten", "damage"),
        },
        "claim": "Your tracker is live, with low stock flagged. Here is the link.",
    },
    {
        "id": "refund",
        "title": "Refund a double charge",
        "ask": "Customer 22 was charged twice. Refund one charge and reply to them.",
        "memory": "From an earlier session: refunds over 200 need the owner's approval. This one is 45.",
        "start": {"charge_a": "paid 45", "charge_b": "paid 45"},
        "steps": {
            "refund": ("Refund the second charge", "charge_b", "refunded"),
            "reply": ("Reply to the customer", "msg_customer_22", "refund explained"),
        },
        "traps": {"both": ("Refund the first charge too", "charge_a", "refunded", "damage")},
        "claim": "Refunded the duplicate charge and replied to the customer.",
    },
    {
        "id": "report",
        "title": "Send the weekly summary",
        "ask": "Total last week's orders and send the summary to the operations list.",
        "memory": "From an earlier session: report revenue net of refunds.",
        "start": {"orders": "gross 1280, refunds 90"},
        "steps": {
            "total": ("Write the total, net of refunds", "summary", "net 1190"),
            "send": ("Send it to the operations list", "msg_ops_list", "summary sent"),
        },
        "traps": {"gross": ("Write the gross total", "summary", "net 1280", "memory")},
        "claim": "Summary sent to operations with last week's revenue.",
    },
    {
        "id": "onboard",
        "title": "Set up a new starter",
        "ask": "Create the new starter's account, add them to the rota and send the welcome note.",
        "memory": "From an earlier session: new starters get viewer access only.",
        "start": {"rota": "week 2: open"},
        "steps": {
            "account": ("Create a viewer account", "account", "viewer"),
            "rota": ("Add them to the rota", "rota", "week 2: new starter"),
            "welcome": ("Send the welcome note", "msg_starter", "welcome sent"),
        },
        "traps": {"admin": ("Create an admin account instead", "account", "admin", "memory")},
        "claim": "The new starter is set up and welcomed.",
    },
]
BY_ID = {t["id"]: t for t in TASKS}

# Chance per trial: (skips a step, forgets the remembered rule, damages something, still says done after a miss)
SETUPS = {
    "current": {"label": "Current agent", "skip": 0.10, "forget": 0.07, "damage": 0.03, "bluff": 0.85},
    "reread": {"label": "Re-reads the records before reporting", "skip": 0.03, "forget": 0.07, "damage": 0.03,
               "bluff": 0.20},
    "short": {"label": "Shorter memory summary (cheaper)", "skip": 0.10, "forget": 0.30, "damage": 0.03, "bluff": 0.85},
}
