import os
from datetime import date, timedelta
from pathlib import Path

import psycopg
from psycopg.rows import dict_row

SCHEMA = Path(__file__).with_name("schema.sql").read_text()

PATIENTS = [(1, "Harold Vance", date(1951, 3, 14)), (2, "Denise Okafor", date(1979, 8, 2)),
            (3, "Ray Castillo", date(1966, 11, 23)), (4, "June Halvorsen", date(1958, 5, 30))]

# patient, drug, class, strength mg, quantity, days supply, filled days ago, prescriber, pharmacy, source
FILLS = [
    (1, "oxycodone", "opioid", 10, 120, 30, 12, "Dr. Amari", "Main campus pharmacy", "VA record"),
    (1, "alprazolam", "benzodiazepine", 1, 60, 30, 9, "Dr. Bell", "Corner Drug", "State PDMP"),
    (1, "oxycodone", "opioid", 10, 90, 30, 44, "Dr. Amari", "Main campus pharmacy", "VA record"),
    (1, "hydrocodone", "opioid", 5, 30, 10, 58, "Dr. Cho", "Lakeside Pharmacy", "State PDMP"),
    (2, "tramadol", "opioid", 50, 90, 30, 16, "Dr. Ruiz", "Main campus pharmacy", "VA record"),
    (2, "tramadol", "opioid", 50, 90, 30, 46, "Dr. Ruiz", "Main campus pharmacy", "VA record"),
    (3, "hydrocodone", "opioid", 10, 60, 30, 20, "Dr. Ng", "Corner Drug", "State PDMP"),
    (3, "hydrocodone", "opioid", 10, 45, 15, 50, "Dr. Patel", "Lakeside Pharmacy", "State PDMP"),
    (3, "morphine", "opioid", 15, 30, 15, 70, "Dr. Sato", "Main campus pharmacy", "VA record"),
    (4, "lisinopril", "other", 10, 30, 30, 25, "Dr. Ruiz", "Main campus pharmacy", "VA record"),
]

# patient, drug, class, strength mg, quantity, days supply, prescriber
RX = [(1, "oxycodone", "opioid", 10, 120, 30, "Dr. Amari"),
      (2, "tramadol", "opioid", 50, 90, 30, "Dr. Ruiz"),
      (3, "hydrocodone", "opioid", 10, 90, 30, "Dr. Ng"),
      (4, "tramadol", "opioid", 50, 30, 10, "Dr. Ruiz")]


def connect() -> psycopg.Connection:
    return psycopg.connect(os.environ["DATABASE_URL"], row_factory=dict_row)


def reset(today: date | None = None) -> None:
    today = today or date.today()
    with connect() as c:
        c.execute(SCHEMA)
        for p in PATIENTS:
            c.execute("INSERT INTO patients VALUES (%s,%s,%s)", p)
        for *head, ago, prescriber, pharmacy, source in FILLS:
            c.execute("INSERT INTO fills (patient_id, drug, drug_class, strength_mg, quantity, days_supply, filled, "
                      "prescriber, pharmacy, source) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                      (*head, today - timedelta(days=ago), prescriber, pharmacy, source))
        for r in RX:
            c.execute("INSERT INTO prescriptions (patient_id, drug, drug_class, strength_mg, quantity, days_supply, "
                      "prescriber) VALUES (%s,%s,%s,%s,%s,%s,%s)", r)
