"""Fictional ads, prior reviewer decisions and labelled eval cases. Every brand here is invented."""

SAMPLES = {
    "card": {"industry": "fintech", "title": "Credit card: paid social ad",
             "text": "Meet the Lumen Card. Guaranteed approval in minutes, even with thin credit.\n"
                     "Enjoy a 0% intro rate for 15 months.\nNo annual fee, ever.\n"
                     "The best card for building credit."},
    "fares": {"industry": "travel", "title": "Airline fare sale: email banner",
              "text": "Fly to Lisbon from $399 round trip.\nOur fares are cheaper than other airlines.\n"
                      "Book by Friday for travel through March."},
    "shots": {"industry": "consumer", "title": "Wellness drink: product page",
              "text": "Greenleaf Gut Shots are clinically proven to support digestion.\n"
                      "One shot a day prevents colds all winter.\nMade with real ginger and no added sugar.\n"
                      "Guaranteed delivery in two days."},
}

PRECEDENTS: list[dict] = [
    {"rule": "GEN-GUAR", "text": "Approval guaranteed for every applicant.", "verdict": "upheld",
     "note": "Promises a credit decision.", "date": "2026-09-14"},
    {"rule": "GEN-GUAR", "text": "Guaranteed delivery by Friday on orders over $30.", "verdict": "dismissed",
     "note": "A shipping promise the company controls, not a promised result.", "date": "2026-10-02"},
    {"rule": "GEN-GUAR", "text": "This card will save you hundreds every year.", "verdict": "upheld",
     "note": "Promises savings.", "date": "2026-10-21"},
    {"rule": "GEN-SUPER", "text": "The best travel card on the market.", "verdict": "upheld",
     "note": "No source or date given.", "date": "2026-08-30"},
    {"rule": "GEN-SUPER", "text": "Rated the #1 snack brand by shoppers.", "verdict": "upheld",
     "note": "Needs the survey name and year.", "date": "2026-11-03"},
    {"rule": "FIN-APR", "text": "Enjoy a 0% intro rate on purchases.", "verdict": "upheld",
     "note": "Must say APR and the rate type.", "date": "2026-09-09"},
    {"rule": "FIN-FEE", "text": "No annual fee, ever.", "verdict": "upheld",
     "note": "Other fees apply; needs the terms link.", "date": "2026-10-11"},
    {"rule": "TRV-PRICE", "text": "Fares from $199 to Denver.", "verdict": "upheld",
     "note": "Taxes and fees not stated.", "date": "2026-09-27"},
    {"rule": "CPG-HEALTH", "text": "Our elderberry gummies prevent the flu.", "verdict": "upheld",
     "note": "Disease prevention claim.", "date": "2026-10-05"},
    {"rule": "CPG-HEALTH", "text": "Crunchy dog treats in three flavors.", "verdict": "dismissed",
     "note": "'Treats' is the product, not a health claim.", "date": "2026-11-12"},
    {"rule": "CPG-CLIN", "text": "Clinically proven to boost energy.", "verdict": "upheld",
     "note": "No study named.", "date": "2026-10-19"},
    {"rule": "GEN-COMP", "text": "Lower fees than the big banks.", "verdict": "upheld",
     "note": "Which banks, which fees, when?", "date": "2026-11-20"},
]

# (industry, ad text, rules that must flag). One ad per case; the whole system (router + agents) is scored.
CASES: list[tuple[str, str, set[str]]] = [
    ("fintech", "Approval guaranteed in 60 seconds.", {"GEN-GUAR"}),
    ("fintech", "Returns are not guaranteed.", set()),
    ("fintech", "Switching will save you $200 a year.", {"GEN-GUAR"}),
    ("fintech", "The best card for students.", {"GEN-SUPER"}),
    ("fintech", "The best card for students. Source: Campus Money survey, 2026.", set()),
    ("fintech", "We act in your best interest.", set()),
    ("fintech", "Get a 0% intro rate for 12 months.", {"FIN-APR"}),
    ("fintech", "Get a 0% intro APR for 12 months.", {"FIN-APR"}),
    ("fintech", "Get a 0% intro APR for 12 months, then a variable APR.", set()),
    ("fintech", "Earn 4.5% interest on savings, variable APY.", {"FIN-APR"}),
    ("fintech", "No annual fee.", {"FIN-FEE"}),
    ("fintech", "No annual fee. See terms for other fees.", set()),
    ("fintech", "Lower rates than other lenders.", {"GEN-COMP"}),
    ("fintech", "Lower rates than other lenders, based on a June 2026 rate survey.", set()),
    ("travel", "Fly to Austin from $89.", {"TRV-PRICE"}),
    ("travel", "Fly to Austin from $89, taxes and fees included.", set()),
    ("travel", "Rated the leading airline for comfort.", {"GEN-SUPER"}),
    ("travel", "Faster than other carriers to Hawaii.", {"GEN-COMP"}),
    ("travel", "Book now for spring travel.", set()),
    ("consumer", "This tea cures headaches.", {"CPG-HEALTH"}),
    ("consumer", "Daily vitamin that prevents colds.", {"CPG-HEALTH"}),
    ("consumer", "Our balm heals cracked skin overnight.", {"CPG-HEALTH"}),
    ("consumer", "Clinically proven to improve sleep.", {"CPG-CLIN"}),
    ("consumer", "Clinically proven to improve sleep in a 2025 study of 80 adults.", set()),
    ("consumer", "Doctor-recommended gummies for kids.", {"CPG-CLIN"}),
    ("consumer", "Made with whole oats and honey.", set()),
    ("consumer", "Better taste than leading brands.", {"GEN-COMP"}),
    ("consumer", "Guaranteed delivery in two days.", set()),
]
