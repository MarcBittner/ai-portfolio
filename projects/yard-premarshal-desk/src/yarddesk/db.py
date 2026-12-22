import os
from pathlib import Path

import psycopg
from psycopg.rows import dict_row

from . import seed

HERE = Path(__file__).parent


def sql(name: str) -> str:
    return (HERE / name).read_text()


def connect():
    return psycopg.connect(os.environ["DATABASE_URL"], row_factory=dict_row)


def reset(conn):
    yard, appointments = seed.extracts()
    conn.execute(sql("schema.sql"))
    with conn.cursor() as cur:
        cur.executemany("INSERT INTO raw_yard VALUES (%s, %s, %s)", [(i, *r) for i, r in enumerate(yard, 1)])
        cur.executemany("INSERT INTO raw_appointments (container_no, pickup_time, trucker) VALUES (%s, %s, %s)",
                        appointments)
    conn.execute(sql("load_yard.sql"))
    load_appointments(conn)


def load_appointments(conn):
    conn.execute(sql("load_appointments.sql"))


def yard_and_due(conn, loaded=False):
    prefix = "loaded_" if loaded else ""
    bay, row, tier = f"{prefix}bay", "loaded_row" if loaded else "row_no", f"{prefix}tier"
    yard = {(b, r): [] for b in range(1, 9) for r in range(1, 5)}
    for c in conn.execute(f"SELECT no, {bay} AS bay, {row} AS row_no FROM containers ORDER BY {tier}, no"):
        yard[(c["bay"], c["row_no"])].append(c["no"])
    due = {a["no"]: a["pickup_at"] for a in conn.execute("SELECT no, pickup_at FROM appointments")}
    return yard, due


def save_moves(conn, moves):
    for move in moves:
        bay, row, tier = (int(x) for x in move["to"][1:].split("-"))
        conn.execute("UPDATE containers SET bay = %s, row_no = %s, tier = %s WHERE no = %s",
                     (bay, row, tier, move["container"]))
