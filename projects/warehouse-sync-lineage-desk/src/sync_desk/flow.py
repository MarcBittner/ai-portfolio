"""Deliver the source records into a warehouse (SQLite here) through a faulty channel, then reconcile."""

import sqlite3

from .data import FAULT_TEXT, FAULTS, SOURCE, TABLES

GUARDS = ("upsert", "version_check", "retry", "dead_letter")


def statement(table: str, upsert: bool, version_check: bool) -> str:
    cols = TABLES[table] + ["version"]
    sql = f"INSERT INTO {table} ({', '.join(cols)}) VALUES ({', '.join('?' * len(cols))})"
    if upsert:
        sets = ", ".join(f"{c} = excluded.{c}" for c in cols[1:])
        sql += f" ON CONFLICT ({cols[0]}) DO UPDATE SET {sets}"
        if version_check:
            sql += f" WHERE excluded.version > {table}.version"
    return sql


def run(guards: dict[str, bool]) -> dict:
    db = sqlite3.connect(":memory:")
    upsert, check = guards["upsert"], guards["version_check"]
    for table, cols in TABLES.items():
        key = " PRIMARY KEY" if upsert else ""
        db.execute(f"CREATE TABLE {table} ({cols[0]}{key}, {', '.join(cols[1:])}, version INTEGER)")
    log, parked = [], []
    for table, rows in SOURCE.items():
        sql = statement(table, upsert, check)
        for row in rows:
            key = row[0]
            fault = FAULTS.get((table, key))
            current = (*row, 2 if fault == "late_old_version" else 1)
            did = "written"
            if fault == "bad_record":
                if guards["dead_letter"]:
                    parked.append({"table": table, "key": key, "reason": f"{TABLES[table][1]} is empty"})
                    did = "parked for a person, with the reason"
                else:
                    did = "rejected and forgotten"
            elif fault == "target_down":
                if guards["retry"]:
                    db.execute(sql, current)
                    did = "retried, then written"
                else:
                    did = "given up after one attempt"
            else:
                db.execute(sql, current)
                if fault == "redelivered":
                    db.execute(sql, current)
                    did = "written from both copies"
                elif fault == "ack_lost" and guards["retry"]:
                    db.execute(sql, current)
                    did = "sent again after no confirmation"
                elif fault == "late_old_version":
                    old = (*row[:3], "intake", *row[4:], 1)
                    db.execute(sql, old)
                    did = "newer change written, then the older one arrived"
            if fault:
                log.append({"table": table, "key": key, "fault": FAULT_TEXT[fault], "result": did})
    held = {(p["table"], p["key"]) for p in parked}
    lost, duplicated, stale, counts = [], [], [], []
    for table, rows in SOURCE.items():
        pk = TABLES[table][0]
        found = dict(
            (k, (n, v))
            for k, n, v in db.execute(f"SELECT {pk}, COUNT(*), MAX(version) FROM {table} GROUP BY {pk}")
        )
        if not upsert:
            # An appended table answers with the last row written.
            for k, v in db.execute(f"SELECT {pk}, version FROM {table} ORDER BY rowid"):
                found[k] = (found[k][0], v)
        for row in rows:
            key = row[0]
            want = 2 if FAULTS.get((table, key)) == "late_old_version" else 1
            if key not in found:
                if (table, key) not in held:
                    lost.append(key)
                continue
            n, version = found[key]
            if n > 1:
                duplicated.append(key)
            if version < want:
                stale.append(key)
        total = db.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        counts.append({"table": table, "source": len(rows), "warehouse": total})
    billed = db.execute("SELECT ROUND(SUM(hours * rate), 2) FROM time_entry").fetchone()[0] or 0
    db.close()
    return {
        "log": log,
        "counts": counts,
        "lost": lost,
        "duplicated": duplicated,
        "stale": stale,
        "parked": parked,
        "billed_in_warehouse": billed,
        "billed_in_source": round(sum(r[3] * r[4] for r in SOURCE["time_entry"]), 2),
        "clean": not (lost or duplicated or stale),
        "sql": statement("matter", upsert, check),
    }
