"""Made-up company: six tools, team rules, four people who move and the log of grants made by hand."""

from datetime import date, timedelta

HANDOVER_DAYS = 15

TOOLS = {
    "mail": ("Mail and files", 12),
    "tickets": ("Tickets", 19),
    "wiki": ("Team wiki", 6),
    "accounting": ("Accounting", 45),
    "payments": ("Payments", 24),
    "customers": ("Customer records", 60),
}

RIGHTS = {
    "mail:staff": "All-staff list",
    "mail:ap": "Accounts payable list",
    "mail:treasury": "Treasury list",
    "mail:support": "Support shared inbox",
    "mail:collections": "Collections shared inbox",
    "mail:marketing": "Marketing list",
    "mail:sales": "Sales list",
    "mail:brandfiles": "Edit brand files",
    "mail:reporting": "Finance reporting list",
    "tickets:invoices": "Work the invoice queue",
    "tickets:support": "Work the support queue",
    "tickets:collections": "Work the collections queue",
    "tickets:campaigns": "Request campaign work",
    "wiki:everyone": "Company pages",
    "wiki:finance": "Finance pages",
    "wiki:service": "Customer service pages",
    "wiki:growth": "Marketing and sales pages",
    "wiki:drafts": "Edit launch drafts",
    "accounting:bills": "Enter and edit bills",
    "accounting:cash": "View cash and bank",
    "accounting:reports": "Read finance reports",
    "accounting:export": "Export the full ledger",
    "payments:enter": "Enter a payment",
    "payments:release": "Release a payment",
    "payments:status": "See payment status",
    "customers:cases": "Handle customer cases",
    "customers:collections": "Record collection notes",
    "customers:campaigns": "Build campaign lists",
    "customers:pipeline": "Manage the sales pipeline",
}

FORBIDDEN_PAIRS = [
    ("payments:enter", "payments:release", "Nobody may both enter a payment and release it."),
]

EVERYONE = ["mail:staff", "wiki:everyone"]

TEAMS = {
    "Accounts payable": ["mail:ap", "tickets:invoices", "wiki:finance", "accounting:bills", "payments:enter"],
    "Treasury": ["mail:treasury", "wiki:finance", "accounting:cash", "payments:release"],
    "Customer support": ["mail:support", "tickets:support", "wiki:service", "customers:cases"],
    "Collections": ["mail:collections", "tickets:collections", "wiki:service", "customers:collections",
                    "payments:status"],
    "Marketing": ["mail:marketing", "tickets:campaigns", "wiki:growth", "customers:campaigns"],
    "Sales": ["mail:sales", "wiki:growth", "customers:pipeline"],
    "Finance reporting": ["mail:reporting", "wiki:finance", "accounting:reports"],
}

MONDAY = date(2027, 1, 4)
HANDOVER_END = MONDAY + timedelta(days=HANDOVER_DAYS)

PEOPLE = {
    "dana": {
        "name": "Dana Okoro", "old": "Accounts payable", "new": "Treasury", "joined": date(2025, 5, 12),
        "lead": "Mara Quist",
        "by_hand": {"accounting:export": ("Lee Varga", date(2026, 3, 2),
                                          "for the ledger migration, a project that has since ended")},
    },
    "sam": {
        "name": "Sam Ferreira", "old": "Customer support", "new": "Collections", "joined": date(2025, 9, 1),
        "lead": "Ivo Brandt",
        "by_hand": {"accounting:reports": ("Nia Castell", date(2026, 7, 13), "to settle one disputed refund")},
    },
    "noor": {
        "name": "Noor Haddad", "old": "Marketing", "new": "Sales", "joined": date(2024, 11, 4),
        "lead": "Teo Marsh",
        "by_hand": {
            "mail:brandfiles": ("Ana Pruitt", date(2026, 4, 20), "for the spring redesign, now finished"),
            "wiki:drafts": None,
        },
    },
    "jonas": {
        "name": "Jonas Weber", "old": "Finance reporting", "new": "Accounts payable", "joined": date(2026, 2, 2),
        "lead": "Priya Sethi",
        "by_hand": {"payments:release": ("Lee Varga", date(2026, 8, 24), "as holiday cover, never removed")},
    },
}


def tool_of(right):
    return right.split(":")[0]


def long_date(day):
    return f"{day.day} {day:%b %Y}"


def week_date(day):
    return f"{day:%a} {day.day} {day:%b}"


def username(person_id):
    return PEOPLE[person_id]["name"].lower().replace(" ", ".") + "@example.com"


def starting_rights(person_id):
    person = PEOPLE[person_id]
    return set(EVERYONE) | set(TEAMS[person["old"]]) | set(person["by_hand"])
