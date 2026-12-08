"""Synthetic operations data for 65 invented practices in 8 states. No patient rows exist anywhere in this database."""

from __future__ import annotations

import random
import sqlite3

STATES = {"TX": 22, "OK": 7, "CO": 8, "MO": 7, "IA": 6, "NE": 5, "TN": 6, "AZ": 4}
MONTHS = [f"2026-{m:02d}" for m in range(1, 9)]
PROFILE = ("steady", "denials", "noshow", "growth")


def practices() -> list[tuple[str, str, str]]:
    out = []
    n = 0
    for state, count in STATES.items():
        for _ in range(count):
            n += 1
            out.append((f"P{n:02d}", f"{state} Practice {n:02d}", state))
    return out


def build() -> sqlite3.Connection:
    rng = random.Random(20260908)
    db = sqlite3.connect(":memory:", check_same_thread=False)
    db.execute("create table practice(id text primary key, name text, state text)")
    db.execute(
        "create table month_fact(practice_id text, month text, production integer, collections integer, appointments integer,"
        " no_shows integer, new_patients integer, claims integer, denied_claims integer, ar_over_90 integer, ar_total integer,"
        " chair_hours_used integer, chair_hours_open integer, overtime_hours integer, payroll_hours integer, primary key(practice_id, month))"
    )
    plist = practices()
    db.executemany("insert into practice values (?,?,?)", plist)
    for pid, _name, state in plist:
        profile = PROFILE[rng.randrange(len(PROFILE))]
        size = rng.uniform(0.7, 1.5)
        for i, month in enumerate(MONTHS):
            appts = int(rng.gauss(560, 40) * size)
            ns_rate = rng.uniform(0.04, 0.07) + (0.06 if profile == "noshow" else 0)
            no_shows = int(appts * ns_rate)
            claims = int(appts * rng.uniform(0.55, 0.65))
            den_rate = rng.uniform(0.04, 0.08) + (0.07 if profile == "denials" and i >= 4 else 0) + (0.01 if state == "TX" else 0)
            prod = int(appts * rng.uniform(205, 245) * (1 + (0.02 * i if profile == "growth" else 0)))
            coll = int(prod * rng.uniform(0.92, 0.98))
            ar_total = int(prod * rng.uniform(0.9, 1.1))
            ar90 = int(ar_total * (rng.uniform(0.08, 0.14) + (0.08 if profile == "denials" and i >= 5 else 0)))
            open_h = int(rng.gauss(900, 40) * size)
            used = int(open_h * rng.uniform(0.68, 0.86))
            pay_h = int(rng.gauss(2100, 120) * size)
            ot = int(pay_h * rng.uniform(0.01, 0.04))
            new_p = int(appts * rng.uniform(0.06, 0.1) * (1.4 if profile == "growth" else 1))
            db.execute(
                "insert into month_fact values (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (pid, month, prod, coll, appts, no_shows, new_p, claims, int(claims * den_rate), ar90, ar_total, used, open_h, ot, pay_h),
            )
    db.commit()
    return db
