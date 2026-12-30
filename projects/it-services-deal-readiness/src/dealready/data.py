"""Made-up sample companies. Money in US dollars for the last twelve months."""


def _line(name, kind, revenue, margin):
    return {"name": name, "kind": kind, "revenue": revenue, "gross_margin": margin}


def _add(label, amount, evidence):
    return {"label": label, "amount": amount, "evidence": evidence}


SAMPLES = {
    "msp": {
        "title": "Managed IT services provider",
        "lines": [_line("Managed services contracts", "recurring", 14_200_000, 46),
                  _line("Cloud and licence resale", "resale", 6_100_000, 14),
                  _line("Projects", "project", 4_300_000, 33),
                  _line("Staffing", "staffing", 1_400_000, 24)],
        "top_customers": [3_900_000, 2_100_000, 1_500_000, 1_100_000, 900_000],
        "reported_ebitda": 3_100_000,
        "add_backs": [_add("Owner salary above a market rate", 420_000, True),
                      _add("One-time office move", 160_000, True),
                      _add("Lost customer's costs that will not recur", 250_000, False)],
        "risks": ["change_of_control", "founder_relationships", "security_gap"],
    },
    "consulting": {
        "title": "Project-led technology consultancy",
        "lines": [_line("Implementation projects", "project", 19_500_000, 36),
                  _line("Support retainers", "recurring", 3_200_000, 44),
                  _line("Contract staffing", "staffing", 5_800_000, 22)],
        "top_customers": [7_400_000, 3_600_000, 2_200_000, 1_700_000, 1_200_000],
        "reported_ebitda": 3_600_000,
        "add_backs": [_add("Failed product effort, now closed", 600_000, True),
                      _add("Bonus said to be discretionary", 500_000, False)],
        "risks": ["contractor_class", "fixed_fee_overrun", "founder_relationships"],
    },
    "services": {
        "title": "Outsourced business services firm",
        "lines": [_line("Processing contracts", "recurring", 27_000_000, 31),
                  _line("Transition projects", "project", 4_000_000, 28)],
        "top_customers": [4_100_000, 3_300_000, 2_900_000, 2_600_000, 2_400_000],
        "reported_ebitda": 4_800_000,
        "add_backs": [_add("Recruiting fees for a site opening", 300_000, True)],
        "risks": ["renewal_wave"],
    },
}

RISKS = {
    "change_of_control": ("Customer contracts let the customer leave on a change of control", "closing",
                          "List every clause by revenue and start consent talks before signing.", 0.5),
    "founder_relationships": ("The founder holds the main customer relationships", "before",
                              "Name a second owner for each top account; plan a retention package and earn-out.", 0.5),
    "security_gap": ("No current independent security report (SOC 2 or ISO 27001)", "before",
                     "Start the audit now; disclose open findings with dates.", 0.25),
    "contractor_class": ("Long-term contractors may be employees in law", "diligence",
                         "Review each contractor, size the back-pay exposure, offer a specific indemnity.", 0.5),
    "fixed_fee_overrun": ("Fixed-fee projects are running over budget", "diligence",
                          "Show cost to complete for every open fixed-fee project.", 0.25),
    "renewal_wave": ("Large contracts all renew within twelve months of closing", "closing",
                     "Renew early where possible; show renewal history by customer.", 0.5),
    "license_transfer": ("Vendor or partner tier does not pass to a buyer automatically", "closing",
                         "Get the vendor's written transfer terms.", 0.25),
}

WHEN = {"before": "Fix before going to market", "diligence": "Answer in diligence", "closing": "Condition of closing"}

# Illustrative EBITDA multiples by kind of revenue. Not market data.
MULTIPLES = {"recurring": 10.0, "project": 6.0, "staffing": 5.0, "resale": 4.0}
