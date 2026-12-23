"""Invented members, claims and EHR records. Seeded, so every build sees the same rows."""

import datetime as dt
import random

import duckdb


def _day(rng, start=dt.date(2025, 1, 1), span=364):
    return start + dt.timedelta(days=rng.randrange(span))


def generate(seed: int = 7, people: int = 600) -> dict[str, list[tuple]]:
    rng = random.Random(seed)
    members, claims, labs, vitals = [], [], [], []

    def claim(source_id, icd10, cpt, status="paid"):
        claims.append((f"C{len(claims) + 1:05d}", source_id, _day(rng), icd10, cpt, status))

    for n in range(1, people + 1):
        person = f"P{n:04d}"
        born = dt.date(rng.randrange(1950, 2006), rng.randrange(1, 13), rng.randrange(1, 28))
        sex = rng.choice("FM")
        plan_id = f"M{n:04d}"
        members.append((plan_id, person, "health plan", born, sex))
        ehr_id = plan_id
        if rng.random() < 0.25:
            ehr_id = f"E{n:04d}"
            members.append((ehr_id, person, "clinic EHR", born, sex))

        if rng.random() < 0.22:
            code = "E10.9" if rng.random() < 0.15 else "E11.9"
            claim(plan_id, code, "99214")
            if rng.random() < 0.7:
                labs.append((ehr_id, "4548-4", _day(rng), round(rng.uniform(5.6, 10.5), 1)))
        if rng.random() < 0.3:
            claim(plan_id, "I10", "99213")
            if rng.random() < 0.85:
                vitals.append((ehr_id, _day(rng), rng.randrange(112, 165), rng.randrange(68, 102)))
        if sex == "F" and rng.random() < 0.55:
            claim(plan_id, "Z12.31", "77067", "reversed" if rng.random() < 0.08 else "paid")
    return {"members": members, "claims": claims, "labs": labs, "vitals": vitals}


SCHEMA = {
    "members": "source_id varchar, person_id varchar, source_system varchar, birth_date date, sex varchar",
    "claims": "claim_id varchar, source_id varchar, service_date date, icd10 varchar, cpt varchar, status varchar",
    "labs": "source_id varchar, loinc varchar, result_date date, value double",
    "vitals": "source_id varchar, reading_date date, systolic integer, diastolic integer",
}


def load(path: str) -> None:
    rows = generate()
    with duckdb.connect(path) as db:
        db.execute("create schema if not exists raw")
        for table, columns in SCHEMA.items():
            db.execute(f"create or replace table raw.{table} ({columns})")
            marks = ",".join("?" * len(rows[table][0]))
            db.executemany(f"insert into raw.{table} values ({marks})", rows[table])
