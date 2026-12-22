"""Invented data. Today is 2026-12-01 in this world."""

USERS = [
    ("Priya Raman", "Analytics", "priya"), ("Marcus Bell", "Player CRM", "marcus"),
    ("Dana Ortiz", "Data Science", "dana"), ("Leo Novak", "Engineering", "leo"),
    ("Grace Kim", "Finance", "grace"), ("Tom Becker", "Risk and Fraud", "tom"),
    ("Ines Duarte", "Player CRM", "ines"), ("Sam Okafor", "Analytics", "sam"),
]

# rule: auto = provision on request, approval = named approver first; anything absent is not allowed.
MATRIX = [
    ("Analytics", "Snowflake", "ANALYST_READ", "auto", None),
    ("Analytics", "Snowflake", "ANALYTICS_TRANSFORM", "approval", "Analytics lead"),
    ("Analytics", "Sigma", "Creator", "approval", "Analytics lead"),
    ("Analytics", "Looker", "User", "auto", None),
    ("Player CRM", "Snowflake", "CRM_READ", "auto", None),
    ("Player CRM", "Sigma", "Viewer", "auto", None),
    ("Player CRM", "Cowork", "Member", "approval", "CRM lead"),
    ("Player CRM", "Optimove", "Campaign editor", "approval", "CRM lead"),
    ("Data Science", "Snowflake", "DS_SANDBOX", "auto", None),
    ("Data Science", "Snowflake", "CORTEX_AGENT_USER", "approval", "Data platform lead"),
    ("Data Science", "StatSig", "Experiment editor", "auto", None),
    ("Engineering", "Snowflake", "LOADER", "approval", "Engineering lead"),
    ("Engineering", "Fullstory", "Standard", "auto", None),
    ("Finance", "Snowflake", "FINANCE_READ", "approval", "Finance controller"),
    ("Finance", "Looker", "Viewer", "auto", None),
    ("Risk and Fraud", "Snowflake", "RISK_PII_READ", "approval", "Compliance officer"),
    ("Risk and Fraud", "Looker", "User", "auto", None),
]

GRANTS = [
    ("priya", "Snowflake", "ANALYST_READ", "2026-11-30"), ("priya", "Sigma", "Creator", "2026-11-28"),
    ("marcus", "Snowflake", "CRM_READ", "2026-11-29"), ("marcus", "Snowflake", "SYSADMIN", "2026-10-02"),
    ("dana", "Snowflake", "DS_SANDBOX", "2026-11-30"), ("leo", "Snowflake", "LOADER", "2026-11-30"),
    ("grace", "Snowflake", "FINANCE_READ", "2026-11-27"), ("ines", "Snowflake", "RISK_PII_READ", "2026-09-14"),
    ("sam", "Looker", "User", "2026-07-19"), ("tom", "Snowflake", "RISK_PII_READ", "2026-11-30"),
]

REQUESTS = [
    ("REQ-101", "sam", "Snowflake", "ANALYST_READ", "New starter, needs the player activity marts", "2026-11-30"),
    ("REQ-102", "tom", "Snowflake", "RISK_PII_READ", "Chargeback review queue", "2026-11-30"),
    ("REQ-103", "ines", "Cowork", "Member", "Draft weekly campaign readouts", "2026-12-01"),
    ("REQ-104", "marcus", "Snowflake", "ACCOUNTADMIN", "Need to see why my query is slow", "2026-12-01"),
    ("REQ-105", "dana", "Snowflake", "CORTEX_AGENT_USER", "Try an agent over the churn features", "2026-12-01"),
]

# (warehouse, owning team or None when shared)
WAREHOUSES = [("BI_WH", "Analytics"), ("DS_WH", "Data Science"), ("CRM_WH", "Player CRM"),
              ("LOAD_WH", "Engineering"), ("SHARED_WH", None)]

# (month, warehouse, team from QUERY_TAG or None, credits)
METERING = [
    ("2026-10", "BI_WH", None, 1240), ("2026-11", "BI_WH", None, 1315),
    ("2026-10", "DS_WH", None, 610), ("2026-11", "DS_WH", None, 1490),
    ("2026-10", "CRM_WH", None, 405), ("2026-11", "CRM_WH", None, 430),
    ("2026-10", "LOAD_WH", None, 880), ("2026-11", "LOAD_WH", None, 905),
    ("2026-10", "SHARED_WH", "Finance", 190), ("2026-11", "SHARED_WH", "Finance", 210),
    ("2026-10", "SHARED_WH", "Risk and Fraud", 240), ("2026-11", "SHARED_WH", "Risk and Fraud", 255),
    ("2026-10", "SHARED_WH", None, 320), ("2026-11", "SHARED_WH", None, 515),
]

LICENSES = [
    ("Snowflake", 140, 118, 0, "2027-06-30"), ("Sigma", 120, 64, 45, "2027-01-31"),
    ("Looker", 80, 77, 60, "2027-04-30"), ("Cowork", 60, 31, 30, "2027-02-28"),
    ("StatSig", 40, 38, 50, "2027-03-31"), ("Fullstory", 25, 11, 80, "2027-01-15"),
    ("Optimove", 20, 19, 90, "2027-08-31"),
]

RUNBOOKS = [
    ("RB-01", "Incremental dbt model hit a duplicate key", r"unique_key|Duplicate row detected", True,
     "Check the source load for a replayed file\nRemove the replayed batch from staging\nRerun the model and its tests"),
    ("RB-02", "Warehouse statement timeout on a scheduled refresh", r"Statement reached its statement.*timeout", True,
     ("Confirm no lock or queue on the warehouse\nRerun once on the larger refresh warehouse\nIf it times out again, "
     "send the query profile to Analytics")),
    ("RB-03", "Role lost access to a rebuilt object", r"Insufficient privileges|does not exist or not authorized",
     False, ("Compare current grants with the access matrix\nDo not grant by hand\nSend the object and role to "
     "Engineering to add a future grant")),
]

INCIDENTS = [
    ("INC-501", "02:10", "dbt", "fct_wagers_daily",
     "Database Error: Duplicate row detected during DML action (unique_key bet_id)"),
    ("INC-502", "04:45", "Sigma", "Player retention workbook refresh",
     "Statement reached its statement or warehouse timeout of 900 second(s) and was canceled."),
    ("INC-503", "05:30", "Snowflake", "Cortex agent: promo eligibility",
     "SQL access control error: Insufficient privileges to operate on schema PROMO"),
    ("INC-504", "06:05", "Optimove", "Nightly audience export",
     "SFTP handshake failed: host key mismatch"),
]

USAGE = {"Snowflake": [96, 103, 109, 118], "Sigma": [71, 69, 66, 64], "Looker": [75, 74, 78, 77],
         "Cowork": [8, 14, 22, 31]}

# (topic, doc searches, tickets still filed, has a guide)
DOCS = [
    ("How do I get Snowflake access?", 64, 5, True), ("Why is my Sigma workbook slow?", 41, 17, False),
    ("Which table has net gaming revenue?", 38, 14, False), ("Reset my Looker login", 22, 2, True),
    ("Using Cowork with player data", 29, 11, False),
]


def load(con):
    con.executemany("INSERT INTO users VALUES (?,?,?)", USERS)
    con.executemany("INSERT INTO matrix VALUES (?,?,?,?,?)", MATRIX)
    con.executemany("INSERT INTO grants VALUES (?,?,?,?)", GRANTS)
    con.executemany("INSERT INTO requests VALUES (?,?,?,?,?,?,'open','',NULL)", REQUESTS)
    # Already closed this month, so turnaround has history.
    con.executemany("INSERT INTO requests VALUES (?,?,?,?,?,?,'granted','',?)", [
        ("REQ-097", "priya", "Looker", "User", "Dashboards", "2026-11-18", 3),
        ("REQ-098", "leo", "Fullstory", "Standard", "Debug checkout", "2026-11-20", 2),
        ("REQ-099", "grace", "Looker", "Viewer", "Month end", "2026-11-24", 5),
        ("REQ-100", "dana", "StatSig", "Experiment editor", "Onboarding test", "2026-11-25", 26),
    ])
    con.executemany("INSERT INTO warehouses VALUES (?,?)", WAREHOUSES)
    con.executemany("INSERT INTO metering VALUES (?,?,?,?)", METERING)
    con.executemany("INSERT INTO licenses VALUES (?,?,?,?,?)", LICENSES)
    con.executemany("INSERT INTO runbooks VALUES (?,?,?,?,?)", RUNBOOKS)
    con.executemany("INSERT INTO incidents VALUES (?,?,?,?,?,'open','')", INCIDENTS)
    con.executemany("INSERT INTO usage_weeks VALUES (?,?,?)",
                    [(w, t, n) for t, series in USAGE.items() for w, n in enumerate(series, 1)])
    con.executemany("INSERT INTO doc_searches VALUES (?,?,?,?)", DOCS)
