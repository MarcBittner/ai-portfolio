import os
import random
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

SCHEMA = Path(__file__).with_name("schema.sql").read_text()

# marker, unit, lab low/high, clinic low/high, critical low/high
RANGES = [
    ("Ferritin", "ng/mL", 15, 150, 50, 120, None, None),
    ("TSH", "mIU/L", 0.45, 4.5, 0.5, 2.5, 0.01, 50),
    ("Vitamin D", "ng/mL", 30, 100, 40, 80, None, 150),
    ("HbA1c", "%", 4.0, 5.6, 4.6, 5.3, None, 10),
    ("Potassium", "mmol/L", 3.5, 5.2, 3.8, 4.8, 2.8, 6.2),
    ("Vitamin B12", "pg/mL", 230, 1245, 500, 1100, None, None),
]

PATIENTS = [("R-1041", "Maya Okafor", date(1984, 3, 9)), ("R-1042", "Jonah Pike", date(1971, 11, 22)),
            ("R-1043", "Lena Fischer", date(1990, 6, 2)), ("R-1044", "Omar Haddad", date(1965, 1, 17)),
            ("R-1045", "Ruth Calder", date(1958, 8, 30)), ("R-1046", "Theo Marsh", date(1996, 12, 5))]

PANELS = {"Thyroid and iron": ["TSH", "Ferritin"], "Metabolic": ["HbA1c", "Potassium"],
          "Vitamins": ["Vitamin D", "Vitamin B12"]}

# Results already waiting: message id, patient, panel, values, hours ago, hours ago signed
WAITING = [
    ("L1-7001", 0, "Thyroid and iron", [3.4, 22], 61, None),
    ("L2-5310", 1, "Metabolic", [5.5, 4.4], 55, 41),
    ("L1-7002", 2, "Vitamins", [26, 610], 30, 6),
    ("L2-5311", 4, "Thyroid and iron", [1.6, 88], 9, None),
]

INBOUND = [
    {"message_id": "L1-7101", "lab": "Northside Lab", "panel": "Metabolic", "mrn": "R-1044", "dob": "1965-01-17",
     "values": [5.9, 6.4]},
    {"message_id": "L2-5402", "lab": "Harbor Diagnostics", "panel": "Vitamins", "mrn": "R-1046", "dob": "1996-12-05",
     "values": [52, 640]},
    {"message_id": "L1-7001", "lab": "Northside Lab", "panel": "Thyroid and iron", "mrn": "R-1041", "dob": "1984-03-09",
     "values": [3.4, 22]},
    {"message_id": "L2-5403", "lab": "Harbor Diagnostics", "panel": "Thyroid and iron", "mrn": "R-1043",
     "dob": "1990-02-06", "values": [2.1, 41]},
]


def connect() -> psycopg.Connection:
    return psycopg.connect(os.environ["DATABASE_URL"], row_factory=dict_row)


def markers(panel: str, values: list[float]) -> Jsonb:
    units = {r[0]: r[1] for r in RANGES}
    return Jsonb([{"marker": m, "value": v, "unit": units[m]} for m, v in zip(PANELS[panel], values)])


def reset() -> None:
    now = datetime.now(UTC)
    ago = lambda h: now - timedelta(hours=h)
    rng = random.Random(7)
    with connect() as c:
        c.execute(SCHEMA)
        for r in RANGES:
            c.execute("INSERT INTO ranges VALUES (%s,%s,%s,%s,%s,%s,%s,%s)", r)
        ids = [c.execute("INSERT INTO patients (mrn, name, dob) VALUES (%s,%s,%s) RETURNING id", p).fetchone()["id"]
               for p in PATIENTS]
        insert = ("INSERT INTO results (message_id, lab, panel, mrn, dob, patient_id, markers, arrived_at,"
                  " signed_at, signed_by, told_at, told_by) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)")

        def add(mid, i, panel, values, arrived, signed, told):
            mrn, _, dob = PATIENTS[i]
            c.execute(insert, (mid, "Northside Lab" if mid.startswith("L1") else "Harbor Diagnostics", panel, mrn, dob,
                               ids[i], markers(panel, values), ago(arrived),
                               None if signed is None else ago(signed), None if signed is None else "Dr. Ames",
                               None if told is None else ago(told), None if told is None else "Sam (nurse)"))

        normal = {"Thyroid and iron": [1.8, 75], "Metabolic": [5.1, 4.2], "Vitamins": [55, 700]}
        for n in range(24):
            arrived = 80 + n * 11
            signed = arrived - rng.uniform(4, 20)
            panel = list(PANELS)[n % 3]
            add(f"H-{n:03}", n % 6, panel, normal[panel], arrived, signed, signed - rng.uniform(8, 44))
        for mid, i, panel, values, arrived, signed in WAITING:
            add(mid, i, panel, values, arrived, signed, None)
