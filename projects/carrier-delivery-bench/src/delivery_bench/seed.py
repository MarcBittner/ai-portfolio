"""Invented people, carriers and history."""

from .catalog import extract

ENGINEERS = (
    ("A. Okafor", "Lagos", 32, ["rating", "billing"]),
    ("B. Lindqvist", "Stockholm", 32, ["rating"]),
    ("C. Ramos", "Austin", 32, ["conversion", "integrations"]),
    ("D. Iyer", "Pune", 36, ["conversion", "billing"]),
    ("E. Novak", "Krakow", 32, ["claims", "integrations"]),
    ("F. Tanaka", "Denver", 32, ["portal", "integrations"]),
    ("G. Mensah", "Toronto", 30, ["claims", "portal"]),
    ("H. Silva", "Lisbon", 32, ["rating", "conversion"]),
)

# (engineer id, first week, last week, hours a week, kind, label)
BOOKINGS = (
    (1, 1, 5, 22, "implementation", "Granite State go-live"),
    (1, 1, 8, 8, "presales", "Sales demos"),
    (2, 1, 4, 26, "implementation", "Granite State rating"),
    (2, 1, 10, 8, "product", "Rating engine feature"),
    (3, 1, 6, 20, "implementation", "Bluestem conversion"),
    (3, 1, 9, 8, "product", "Import tooling feature"),
    (4, 1, 7, 24, "implementation", "Bluestem conversion"),
    (5, 1, 4, 18, "expansion", "Lakeside claims add-on"),
    (5, 3, 9, 10, "product", "Claims API feature"),
    (6, 1, 6, 16, "product", "Portal redesign"),
    (6, 1, 3, 10, "presales", "RFP responses"),
    (7, 1, 5, 20, "expansion", "Lakeside portal"),
    (8, 1, 3, 30, "implementation", "Granite State conversion"),
    (8, 4, 10, 14, "product", "Forms library feature"),
)

# (carrier, title, kind, target week, note)
REQUESTS = (
    ("Harbor Mutual", "Commercial auto in Texas", "expansion", 6,
     "Harbor wants to write commercial auto. First state is Texas. "
     "Their agents want to quote and bind it in the portal. Finance needs monthly installment billing."),
    ("Prairie Farm Mutual", "New customer: leave the old system", "presales", 7,
     "They want to convert all in-force policies off the old system. They run six payment plans with autopay. "
     "Leadership asked for analytics on written premium."),
    ("Coastal Indemnity", "Claims intake from a call center vendor", "expansion", 7,
     "A call center vendor will take first notice of loss after storms. "
     "Deductibles must be collected by card payments."),
)

STEPS = (
    ("rate_tables", "Key rate tables in from filing spreadsheets", "Load spreadsheets with a validated importer", 70),
    ("mapping", "Map legacy policy fields by hand", "Generate field maps from profiled data, review the exceptions", 60),
    ("regression", "Re-check sample premiums by hand", "Replay a rated-policy suite on every change", 75),
    ("environment", "Set up a carrier test environment", "Provision it from a template", 85),
)

# step: (runs, hours per run, waiting days)
HISTORY = {
    "rate_tables": (30, 7.5, 3.0),
    "mapping": (22, 9.0, 5.0),
    "regression": (48, 3.5, 2.0),
    "environment": (14, 5.5, 4.0),
}
CARRIERS = ("Granite State", "Bluestem", "Lakeside", "Red River", "Summit Mutual")


def seed(cur):
    cur.executemany("INSERT INTO engineer (name, region, weekly_hours, skills) VALUES (%s, %s, %s, %s)", ENGINEERS)
    cur.executemany(
        "INSERT INTO booking (engineer_id, week, hours, kind, label) VALUES (%s, %s, %s, %s, %s)",
        [(who, week, hours, kind, label) for who, first, last, hours, kind, label in BOOKINGS for week in range(first, last + 1)],
    )
    for carrier, title, kind, target, note in REQUESTS:
        cur.execute(
            "INSERT INTO request (carrier, title, kind, target_week, note) VALUES (%s, %s, %s, %s, %s) RETURNING id",
            (carrier, title, kind, target, note),
        )
        request_id = cur.fetchone()["id"]
        cur.executemany(
            "INSERT INTO requirement (request_id, code, source) VALUES (%s, %s, %s)",
            [(request_id, code, source) for code, source in extract(note)],
        )
    cur.executemany("INSERT INTO step (code, name, automation, saving_pct) VALUES (%s, %s, %s, %s)", STEPS)
    cur.executemany(
        "INSERT INTO task_log (step, week, carrier, hours, wait_days) VALUES (%s, %s, %s, %s, %s)",
        [
            (step, -(i % 12), CARRIERS[i % len(CARRIERS)], hours + (i % 3) - 1, wait + (i % 5) - 2 if wait >= 2 else wait)
            for step, (runs, hours, wait) in HISTORY.items()
            for i in range(runs)
        ],
    )
