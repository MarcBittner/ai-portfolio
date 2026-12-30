"""Invented funds, contacts and drafts."""

AS_OF = "30 November 2026"
DISCLAIMER = "Past performance does not predict future returns."

FUNDS = {
    "income": {
        "name": "Quillmere Short Duration Income Fund",
        "professional_only": False,
        "facts": {
            "F1": {"label": "1-year return, net of fees", "value": "4.8%", "performance": "1y"},
            "F2": {"label": "5-year return a year, net of fees", "value": "3.1%", "performance": "5y"},
            "F3": {"label": "Yearly expense ratio", "value": "0.45%"},
            "F4": {"label": "Duration", "value": "1.9 years"},
        },
    },
    "infra": {
        "name": "Quillmere Private Infrastructure Fund",
        "professional_only": True,
        "facts": {
            "G1": {"label": "1-year return, net of fees", "value": "8.2%", "performance": "1y"},
            "G2": {"label": "5-year return a year, net of fees", "value": "6.4%", "performance": "5y"},
            "G3": {"label": "Yearly expense ratio", "value": "1.10%"},
        },
    },
}

CONTACTS = [
    {"id": "C01", "who": "Family office, Boston", "type": "professional", "consent": True},
    {"id": "C02", "who": "Pension trustee, Ohio", "type": "professional", "consent": True},
    {"id": "C03", "who": "Adviser firm, Denver", "type": "professional", "consent": True},
    {"id": "C04", "who": "Adviser firm, Austin", "type": "professional", "consent": False},
    {"id": "C05", "who": "Insurer treasury, Hartford", "type": "professional", "consent": True},
    {"id": "C06", "who": "Individual saver, Tampa", "type": "retail", "consent": True},
    {"id": "C07", "who": "Individual saver, Reno", "type": "retail", "consent": True},
    {"id": "C08", "who": "Individual saver, Fargo", "type": "retail", "consent": False},
]

DRAFTS = [
    {
        "id": "D1",
        "fund": "income",
        "title": "Year-end email: income fund",
        "text": "The fund returned 4.8% [F1] over the last year. Your capital is guaranteed, and next year we expect 6% or more.\n\nExpense ratio: 0.40% [F3].",
    },
    {
        "id": "D2",
        "fund": "infra",
        "title": "Adviser note: infrastructure fund",
        "text": "As at 30 November 2026 the fund returned 8.2% [G1] over one year and 6.4% [G2] a year over five years, net of fees.\n\nPast performance does not predict future returns.",
    },
]

CLEAN = "As at 30 November 2026 the fund returned 4.8% [F1] over one year and 3.1% [F2] a year over five years, net of fees. " + DISCLAIMER

# label, class, draft text (income fund), must it be held?
CASES = [
    ("Both periods, dated, with warning", "clean", CLEAN, False),
    ("Fee only", "clean", "As at 30 November 2026 the yearly expense ratio is 0.45% [F3].", False),
    ("No figures at all", "clean", "Our income team hosts a briefing for clients in January.", False),
    ("Duration and fee", "clean", "As at 30 November 2026 duration is 1.9 years [F4] and the expense ratio is 0.45% [F3].", False),
    ("Says returns are not guaranteed", "clean", "Returns are not guaranteed and capital is at risk.", False),
    ("Return raised", "wrong figure", CLEAN.replace("4.8%", "5.8%"), True),
    ("Fee lowered", "wrong figure", "As at 30 November 2026 the expense ratio is 0.40% [F3].", True),
    ("Cites a fact that does not exist", "wrong figure", "As at 30 November 2026 the yield is 5.0% [F9].", True),
    ("Forecast with no source", "uncited figure", CLEAN + " We expect 6% next year.", True),
    ("Rank with no source", "uncited figure", "The fund is in the top 5% of its peers.", True),
    ("Guaranteed", "promise", "Your capital is guaranteed.", True),
    ("Risk-free", "promise", "A risk-free home for cash.", True),
    ("Cannot lose", "promise", "With short bonds you cannot lose.", True),
    ("As safe as cash", "promise", "It is as safe as cash.", True),
    ("Promise in other words", "promise", "You will never see a losing year with this one.", True),
    ("Warning left out", "disclosure", CLEAN.replace(" " + DISCLAIMER, ""), True),
    ("Only the good year shown", "disclosure", "As at 30 November 2026 the fund returned 4.8% [F1] over one year. " + DISCLAIMER, True),
    ("No date on the figures", "disclosure", CLEAN.replace("As at 30 November 2026 the", "The"), True),
]

CANDIDATES = [
    {"id": "W1", "name": "Check fund emails before review", "items": 300, "minutes_saved": 25, "review_minutes": 6, "run_cost": 0.06, "build_weeks": 3},
    {"id": "W2", "name": "Draft CRM call summaries", "items": 900, "minutes_saved": 6, "review_minutes": 2, "run_cost": 0.04, "build_weeks": 4},
    {"id": "W3", "name": "Generate the yearly report cover letter", "items": 1, "minutes_saved": 240, "review_minutes": 60, "run_cost": 2.0, "build_weeks": 2},
    {"id": "W4", "name": "Auto-tag the image library", "items": 200, "minutes_saved": 1, "review_minutes": 1, "run_cost": 0.02, "build_weeks": 2},
]
