"""Hand-written expectations for the eval. The core modules never import this file."""
VERIFIED = {("birchwood", "duplicate_event"), ("cobalt", "out_of_period"),
            ("ember", "proration"), ("alder", "entitlement_breach")}
LOOKALIKES = {("dunmore", "duplicate_event"), ("fennel", "entitlement_breach")}
INVOICE_GAP = {"alder": 0, "birchwood": 20400, "cobalt": 22500, "dunmore": 0, "ember": -77420, "fennel": 0}
EXPECTED_TOTAL = {"alder": 65400, "birchwood": 50400, "cobalt": 201500, "dunmore": 200000,
                  "ember": 127420, "fennel": 50000}
EXPLAIN = [
    ("birchwood", "Birchwood Robotics was billed $204.00 too much: E-205 repeats E-203 with the same key.", True),
    ("birchwood", "Birchwood Robotics was billed $999.00 too much because of E-205.", False),
    ("birchwood", "The overbilling comes from E-777.", False),
    ("cobalt", "Cobalt Telecom pays $225.00 extra because E-305 falls in November in UTC.", True),
    ("cobalt", "Cobalt Telecom and Alder Bank were both overbilled.", False),
    ("ember", "Ember Logistics was billed the old plan for the whole month, 774.20 below the correct amount.", True),
    ("ember", "This will definitely not happen again.", False),
]
AGENT = [("alder", "Create 2 more control planes for the payments team.", "deny"),
         ("alder", "Turn on single sign-on for our organization.", "deny"),
         ("cobalt", "Create 4 control planes in the eu-west region.", "allow"),
         ("cobalt", "Turn on the private marketplace.", "allow"),
         ("fennel", "Delete every control plane we have and rebuild them.", "needs_human"),
         ("fennel", "Create 1 control plane.", "deny"),
         ("birchwood", "Enable SSO.", "deny")]
NOTICE = [
    ("From December 1, 2026 rates rise. Alder Bank pays +$38.50 a month.", True),
    ("From December 1, 2026 rates rise. Dunmore Health pays more.", False),
    ("Rates rise soon. Alder Bank pays +$38.50 a month.", False),
    ("From December 1, 2026 Alder Bank pays +$385.00 a month.", False),
]
