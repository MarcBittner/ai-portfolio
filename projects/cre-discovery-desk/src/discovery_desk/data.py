"""Made-up firm, people and numbers."""

NOTES = [
    {"who": "Underwriting lead", "text": "Retyping rent rolls and operating statements into our underwriting model takes 9 hours per deal, and we screen 14 deals a month."},
    {"who": "Closing manager", "text": "Abstracting covenants from a loan agreement takes 5 hours per loan. We close 8 loans a month and a missed date has cost us a fee."},
    {"who": "Acquisitions associate", "text": "The deal pipeline is a spreadsheet. Updating it from broker emails takes 6 hours a week."},
    {"who": "Asset manager", "text": "Quarterly reports are painful and everyone hates putting them together."},
]

USE_CASES = {
    "underwriting": {
        "name": "Rent roll and statement intake", "words": r"rent roll|operating statement|t-?12|underwrit",
        "unit": "deal", "readiness": 4, "fit": 0.7, "weeks": 5,
        "ai": "Reads the files and fills the model inputs, each with its source page.",
        "person": "An underwriter checks every figure and owns the assumptions and the decision.",
        "data": "50 past deals with the source files and the model as it was finally filled",
    },
    "loan_docs": {
        "name": "Loan covenant abstraction", "words": r"covenant|loan agreement|abstract",
        "unit": "loan", "readiness": 3, "fit": 0.6, "weeks": 5,
        "ai": "Drafts the covenant and date list with the clause it came from.",
        "person": "Closing or counsel confirms each term; the tool gives no legal reading.",
        "data": "30 signed agreements with amendments and the abstracts done by hand",
    },
    "pipeline": {
        "name": "Deal pipeline from broker email", "words": r"pipeline|broker|crm",
        "unit": "update", "readiness": 2, "fit": 0.8, "weeks": 3,
        "ai": "Proposes a new or changed pipeline row from each email.",
        "person": "The associate accepts or rejects each row; nothing is overwritten by itself.",
        "data": "Three months of forwarded broker emails and the matching spreadsheet history",
    },
    "reporting": {
        "name": "Quarterly asset report draft", "words": r"quarterly|report",
        "unit": "report", "readiness": 2, "fit": 0.5, "weeks": 6,
        "ai": "Drafts the narrative from figures that code has already computed.",
        "person": "The asset manager writes the judgement and signs.",
        "data": "Four past quarters of reports and the ledgers behind them",
    },
}

CHECKS = {
    "owner": "A named client owner has 2 hours a week for review",
    "sample": "The past files to test on are in our hands",
    "baseline": "Time and errors today were measured on that sample",
    "security": "The client's IT approved where the files are processed",
    "fallback": "The team knows how to work by hand if it stops",
}
