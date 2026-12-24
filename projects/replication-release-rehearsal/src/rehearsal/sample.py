"""The invented case system of a wage inspection office, its reports, and three releases to try."""

import json
import random
from datetime import date, timedelta

SCHEMA = """
CREATE TABLE investigators (investigator_id int PRIMARY KEY, full_name varchar(60) NOT NULL, district varchar(20) NOT NULL);
CREATE TABLE employers (employer_id int PRIMARY KEY, trade_name varchar(80) NOT NULL, industry varchar(30) NOT NULL);
CREATE TABLE cases (case_id int PRIMARY KEY, employer_id int NOT NULL REFERENCES employers, investigator_id int NOT NULL
  REFERENCES investigators, district varchar(20) NOT NULL, status varchar(12) NOT NULL, opened_on date NOT NULL);
CREATE TABLE back_wages (wage_id int PRIMARY KEY, case_id int NOT NULL REFERENCES cases, amount numeric(8,2) NOT NULL,
  paid_on date);
CREATE TABLE case_notes (note_id int PRIMARY KEY, case_id int NOT NULL REFERENCES cases, body text NOT NULL,
  CONSTRAINT case_notes_body_length CHECK (char_length(body) <= 30000));
"""
TABLES = ["employers", "investigators", "cases", "back_wages", "case_notes"]

REPORTS = {
    "open_cases": (
        "Open cases by district",
        "SELECT district, count(*) AS cases FROM cases WHERE status <> 'Closed' GROUP BY district",
    ),
    "back_wages_owed": (
        "Back wages still owed, in dollars",
        "SELECT c.district, sum(w.amount) AS owed FROM back_wages w JOIN cases c ON c.case_id = w.case_id "
        "WHERE w.paid_on IS NULL GROUP BY c.district",
    ),
    "signed_agreements": (
        "Notes that end in a signed agreement",
        "SELECT c.district, count(*) AS notes FROM case_notes n JOIN cases c ON c.case_id = n.case_id "
        "WHERE n.body LIKE '%Agreement signed.' GROUP BY c.district",
    ),
}

DISTRICTS = ["North", "Harbor", "Valley", "Lakes"]
_FIRST = ["Avery", "Blake", "Casey", "Devon", "Ellis", "Finley", "Gray", "Harper", "Indigo", "Jules", "Kai", "Lane"]
_LAST = ["Moss", "Okafor", "Pine", "Quill", "Reyes", "Stone", "Tran", "Underhill", "Vale", "West", "Young", "Zeller"]
_PLACE = [
    "Bluebell",
    "Copperline",
    "Dunmore",
    "Eastgate",
    "Foxglove",
    "Granite",
    "Hillcrest",
    "Ironwood",
    "Juniper",
    "Kestrel",
]
_TRADE = [("Diner", "Food service"), ("Roofing", "Construction"), ("Laundry", "Cleaning"), ("Farm", "Agriculture")]


def rows() -> dict[str, list[tuple]]:
    r = random.Random(118)
    people = [(i + 1, f"{_FIRST[i]} {_LAST[i]}", DISTRICTS[i % 4]) for i in range(12)]
    firms = [(i + 1, f"{_PLACE[i % 10]} {_TRADE[i // 10][0]}", _TRADE[i // 10][1]) for i in range(40)]
    cases = []
    for i in range(320):
        who = people[r.randrange(12)]
        status = r.choice(["Open", "Open", "Review", "Closed", "Closed"])
        cases.append((1001 + i, 1 + r.randrange(40), who[0], who[2], status, date(2026, 1, 5) + timedelta(days=i)))
    wages = [
        (
            5001 + i,
            cases[r.randrange(320)][0],
            f"{r.randrange(18_000, 940_000) / 100:.2f}",
            None if r.random() < 0.6 else date(2026, 11, 1) + timedelta(days=r.randrange(28)),
        )
        for i in range(260)
    ]
    notes = [
        (
            9001 + i,
            cases[r.randrange(320)][0],
            "Payroll records asked for. " + ("Agreement signed." if i % 7 == 0 else "Waiting for time sheets."),
        )
        for i in range(420)
    ]
    return {"investigators": people, "employers": firms, "cases": cases, "back_wages": wages, "case_notes": notes}


RELEASE = """-- Case system, release 118
ALTER TABLE cases ADD COLUMN repeat_employer boolean NOT NULL DEFAULT false;

UPDATE cases SET repeat_employer = true
 WHERE employer_id IN (SELECT employer_id FROM cases GROUP BY employer_id HAVING count(*) > 10);

ALTER TABLE back_wages ALTER COLUMN amount TYPE numeric(12,2);

ALTER TABLE case_notes DROP CONSTRAINT case_notes_body_length;

CREATE TABLE payment_plans (
  plan_id   int PRIMARY KEY,
  case_id   int NOT NULL REFERENCES cases,
  monthly   numeric(10,2) NOT NULL,
  first_due date NOT NULL
);

CREATE TABLE case_handoffs (
  case_id         int NOT NULL REFERENCES cases,
  investigator_id int NOT NULL REFERENCES investigators,
  handed_over_at  timestamp NOT NULL
);

CREATE INDEX case_notes_by_case ON case_notes (case_id);
"""

CLEANUP = """-- Case system, release 119: clean-up
ALTER TABLE cases RENAME COLUMN opened_on TO received_on;

ALTER TABLE cases DROP COLUMN district;

DROP TABLE back_wages;
"""

QUIET = """-- Case system, release 120: indexes and one new table
CREATE INDEX cases_by_status ON cases (status);

ALTER TABLE employers ADD COLUMN website varchar(120);

CREATE TABLE case_visits (
  visit_id int PRIMARY KEY,
  case_id  int NOT NULL REFERENCES cases,
  held_on  date NOT NULL
);
"""


def _include(n: int, table: str) -> dict:
    return {
        "rule-type": "selection",
        "rule-id": str(n),
        "rule-name": str(n),
        "object-locator": {"schema-name": "public", "table-name": table},
        "rule-action": "include",
    }


def show(data: dict) -> str:
    return json.dumps(data, indent=2) + "\n"


MAPPINGS = show({"rules": [_include(i + 1, t) for i, t in enumerate(["case%", "employers", "investigators", "back_wages"])]})
SETTINGS = show(
    {
        "TargetMetadata": {"SupportLobs": True, "FullLobMode": False, "LimitedSizeLobMode": True, "LobMaxSize": 32},
        "ChangeProcessingDdlHandlingPolicy": {
            "HandleSourceTableDropped": True,
            "HandleSourceTableTruncated": True,
            "HandleSourceTableAltered": True,
        },
        "ErrorBehavior": {"DataErrorPolicy": "LOG_ERROR", "TableErrorPolicy": "SUSPEND_TABLE"},
        "ValidationSettings": {"EnableValidation": False},
    }
)
ENDPOINT = show({"PluginName": "test-decoding", "CaptureDdls": True, "MapBooleanAsBoolean": False})

SAMPLES = [("Release 118", RELEASE), ("119: clean-up", CLEANUP), ("120: quiet", QUIET)]


def start() -> dict:
    return {
        "mode": "before",
        "release": RELEASE,
        "mappings": MAPPINGS,
        "settings": SETTINGS,
        "endpoint": ENDPOINT,
        "source_fix": "",
        "before_sql": "",
        "after_sql": "",
        "reload": [],
    }
