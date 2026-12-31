"""Made-up systems of a made-up affinity insurance membership administrator."""

SYSTEMS = {
    "member": ("Member Admin", "legacy", "22-year-old system of record for members and policies"),
    "enroll": ("Enrollment Portal", "legacy", "Web forms where members join and change cover"),
    "billing": ("Premium Billing", "legacy", "Invoices, drafts and lapse notices"),
    "agent": ("Agent Portal", "current", "Where agents quote and service"),
    "partner": ("Association Portal", "current", "What partner associations see"),
    "claims": ("Claims Intake", "current", "First notice of a claim"),
    "letters": ("Letter Generator", "current", "Policy documents and notices"),
    "rating": ("Rating Engine", "current", "Premium calculation"),
    "ledger": ("Finance Ledger", "current", "General ledger"),
}

SHARED, FILE, SCRAPE, REST, GRAPHQL = "shared database", "nightly file", "screen scraping", "REST API", "GraphQL API"

# id: (consumer, provider, what moves, how, weeks to move to an API, version, owner, documented)
LINKS = {
    "agent-member": ("agent", "member", "policy lookup and changes", SHARED, 5, None, None, False),
    "partner-member": ("partner", "member", "member roster", FILE, 3, None, None, False),
    "claims-member": ("claims", "member", "cover check at first notice", SCRAPE, 4, None, None, False),
    "letters-member": ("letters", "member", "names, addresses, cover", SHARED, 3, None, None, False),
    "billing-member": ("billing", "member", "who owes what", SHARED, 6, None, None, False),
    "enroll-member": ("enroll", "member", "new and changed members", FILE, 4, None, None, False),
    "agent-enroll": ("agent", "enroll", "application status", SCRAPE, 3, None, None, False),
    "partner-enroll": ("partner", "enroll", "enrollment counts", FILE, 2, None, None, False),
    "letters-enroll": ("letters", "enroll", "welcome packet data", FILE, 2, None, None, False),
    "ledger-billing": ("ledger", "billing", "premium receipts", FILE, 3, None, None, False),
    "agent-billing": ("agent", "billing", "balance and lapse status", SHARED, 4, None, None, False),
    "letters-billing": ("letters", "billing", "lapse notices", SHARED, 2, None, None, False),
    "agent-rating": ("agent", "rating", "quotes", REST, 0, "v2", "Quoting team", True),
    "enroll-rating": ("enroll", "rating", "premium at sign-up", REST, 0, "v1", "Quoting team", False),
    "partner-claims": ("partner", "claims", "claim status", GRAPHQL, 0, "v1", None, True),
}

# Data conversion trial: id: (records that do not match, what is wrong, the rule that fixes it)
MISMATCHES = {
    "member": {
        "dates": (412, "birth dates stored as 2 digit years", "Read the century from the policy start date"),
        "dupes": (137, "one person under two member numbers", "Merge on name, birth date and postcode"),
        "lapsed": (58, "lapsed cover still marked active", "Take the status from billing's last paid month"),
    },
    "enroll": {
        "drafts": (890, "abandoned applications counted as members", "Leave unsigned applications out"),
        "codes": (64, "old plan codes with no new plan", "Map each old code to a current plan"),
    },
    "billing": {
        "cents": (233, "balances off by rounding", "Recompute from receipts, not stored totals"),
        "orphans": (19, "receipts with no policy", "Hold in a suspense account for finance"),
    },
}
