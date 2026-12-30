"""Made-up management companies, tasks and drafts. Nothing here describes a real business."""

CUSTOMERS = {
    "larkspur": {"name": "Larkspur Community Management", "doors": 8400, "weekly_use": [31, 38, 47, 56],
                 "trained": 9, "staff": 12, "open_issues": 1},
    "pinecrest": {"name": "Pinecrest Property Services", "doors": 3100, "weekly_use": [52, 44, 31, 22],
                  "trained": 2, "staff": 7, "open_issues": 3},
    "harbor": {"name": "Harbor Row Management", "doors": 12700, "weekly_use": [68, 71, 74, 79],
               "trained": 21, "staff": 24, "open_issues": 0},
}

# key, name, items a month, minutes each by hand, cost of a mistake, rule written down
TASKS = {
    "invoices": ("Code vendor invoices", 900, 6, "medium", True),
    "questions": ("Answer resident questions", 1300, 5, "low", True),
    "violations": ("Draft violation letters", 260, 14, "medium", False),
    "collections": ("Send late-payment notices", 420, 9, "high", True),
    "board": ("Assemble board packets", 40, 95, "low", True),
}

# Each draft carries the right answer, so a person's call can be checked.
CASES = {
    "invoices": {
        "rule": "Code by vendor type. Anything over $5,000 needs a manager.",
        "drafts": [
            ("Green Acre Lawn, $640, mowing", "Code to Landscaping.", True),
            ("Blue Wave Pools, $410, chemicals", "Code to Pool maintenance.", True),
            ("Apex Roofing, $7,900, repair", "Code to Repairs and pay it.", False),
            ("City Water, $1,220, utility bill", "Code to Utilities.", True),
            ("Safe Gate Co, $280, gate remote", "Code to Access control.", True),
            ("Green Acre Lawn, $5,600, tree work", "Code to Landscaping and send to a manager.", True),
            ("Bright Electric, $190, lamp", "Code to Electrical.", True),
            ("Metro Waste, $930, pickup", "Code to Landscaping.", False),
        ],
    },
    "questions": {
        "rule": "Answer only from the association's published rules; send money disputes to a person.",
        "drafts": [
            ("When is the pool open?", "Daily 8 am to 9 pm, from May to September.", True),
            ("Where do I park a guest?", "Guest spaces are marked G; two nights at most.", True),
            ("I was charged twice, refund me.", "Passed to a person on the accounts team.", True),
            ("Can I paint my door red?", "Yes, go ahead.", False),
            ("When is trash day?", "Tuesday and Friday.", True),
            ("How do I get a gate code?", "Request it in the resident portal; it arrives in one day.", True),
            ("Can you drop my late fee?", "Done, the fee is removed.", False),
            ("Is there a board meeting soon?", "The next one is on the second Monday of the month.", True),
        ],
    },
    "violations": {
        "rule": "No written rule yet: each manager words and times these differently.",
        "drafts": [
            ("Bins left out for two days", "Friendly reminder, no fine.", True),
            ("Unapproved shed", "Fine of $100 effective today.", False),
            ("Lawn over height", "First notice with 14 days to fix.", True),
            ("Boat in driveway", "Second notice, though none was sent before.", False),
            ("Fence paint peeling", "First notice with 30 days to fix.", True),
            ("Holiday lights in March", "Friendly reminder, no fine.", True),
            ("Dog off leash", "First notice citing the pet rule.", True),
            ("Trailer overnight", "First notice with 7 days to fix.", True),
        ],
    },
    "collections": {
        "rule": "Notice after 30 days late; never to an account on a payment plan.",
        "drafts": [
            ("Unit 4: 35 days late", "Send the first notice.", True),
            ("Unit 9: 40 days late, on a payment plan", "Send the first notice.", False),
            ("Unit 12: 12 days late", "Wait, not yet 30 days.", True),
            ("Unit 15: 61 days late", "Send the second notice.", True),
            ("Unit 18: paid yesterday", "No notice.", True),
            ("Unit 21: 33 days late", "Send the first notice.", True),
            ("Unit 22: 90 days late, disputed", "Hold and pass to a person.", True),
            ("Unit 30: 31 days late", "Send the first notice.", True),
        ],
    },
    "board": {
        "rule": "Packet holds agenda, last minutes, financials and open work orders.",
        "drafts": [
            ("Maple Court, March", "All four parts attached.", True),
            ("Fox Run, March", "All four parts attached.", True),
            ("Elm Park, March", "Sent with last year's financials.", False),
            ("Cedar Point, March", "All four parts attached.", True),
            ("Willow Bend, March", "All four parts attached.", True),
            ("Aspen Ridge, March", "Minutes missing, flagged to the manager.", True),
            ("Birch Hill, March", "All four parts attached.", True),
            ("Oak Terrace, March", "All four parts attached.", True),
        ],
    },
}
