import os
import secrets
import uuid
from pathlib import Path

import psycopg
from psycopg.rows import dict_row

from stimconsole import sealed, seed

MAX_WORKSPACES = 100
MAX_PENDING = 30


def connect():
    return psycopg.connect(os.environ["DATABASE_URL"], row_factory=dict_row)


def init() -> None:
    with connect() as con:
        con.execute(Path(__file__).with_name("schema.sql").read_text())
        # The sealing key is new on every start, so records still waiting can no longer be opened.
        con.execute("delete from outbox where sent is null")


def _seed(con, ws: str) -> None:
    with con.cursor() as cur:
        cur.executemany("insert into patient values (%s,%s,%s,%s,%s)", [(ws, *p[:4]) for p in seed.PATIENTS])
        cur.executemany(
            "insert into course_session (workspace, record_id, patient, number, pulses, planned_pulses, pauses,"
            " max_offset_mm, outcome, phq9) values (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)", list(seed.sessions(ws)))


def new_workspace() -> str:
    ws = secrets.token_urlsafe(18)
    with connect() as con:
        con.execute("delete from workspace where id in (select id from workspace order by seen desc offset %s)",
                    (MAX_WORKSPACES - 1,))
        con.execute("insert into workspace (id) values (%s)", (ws,))
        _seed(con, ws)
    return ws


def reset(ws: str) -> None:
    with connect() as con:
        for table in ("patient", "course_session", "outbox", "audit"):
            con.execute(f"delete from {table} where workspace = %s", (ws,))
        con.execute("update workspace set online = true where id = %s", (ws,))
        _seed(con, ws)


def exists(ws: str) -> bool:
    with connect() as con:
        return con.execute("update workspace set seen = now() where id = %s returning id", (ws,)).fetchone() is not None


def patients(ws: str, code: str | None = None) -> list[dict]:
    with connect() as con:
        rows = con.execute(
            "select code, age, motor_threshold, planned from patient where workspace = %s"
            " and (%s::text is null or code = %s) order by code", (ws, code, code)).fetchall()
        for row in rows:
            row["sessions"] = con.execute(
                "select number, pulses, planned_pulses, pauses, max_offset_mm, outcome, phq9 from course_session"
                " where workspace = %s and patient = %s order by number, received", (ws, row["code"])).fetchall()
    for row in rows:
        row.update(summary(row["sessions"]))
    return rows


def summary(sessions: list[dict]) -> dict:
    taken = [s["phq9"] for s in sessions if s["phq9"] is not None]
    done = len(sessions)
    if not taken:
        return {"done": done, "baseline": None, "latest": None, "status": "not started"}
    first, last = taken[0], taken[-1]
    # Common PHQ-9 definitions: remission below 5, response a drop of half or more.
    status = "remission" if last < 5 else "response" if last <= first / 2 else "no response yet"
    if done < 2:
        status = "baseline only"
    return {"done": done, "baseline": first, "latest": last, "status": status}


def audit(con, ws: str, event: str, detail: str) -> None:
    con.execute("insert into audit (workspace, event, detail) values (%s,%s,%s)", (ws, event, detail))
    con.execute("delete from audit where id in (select id from audit where workspace = %s order by id desc offset 50)",
                (ws,))


def context(ws: str, record_id) -> str:
    return f"{ws}:{record_id}"


def queue(ws: str, record: dict) -> str:
    """The device seals the record before it is stored for upload."""
    record_id = uuid.uuid4()
    nonce, ciphertext = sealed.seal(record, context(ws, record_id))
    with connect() as con:
        con.execute("insert into outbox (workspace, record_id, nonce, ciphertext) values (%s,%s,%s,%s)",
                    (ws, record_id, nonce, ciphertext))
        con.execute(
            "delete from outbox where workspace = %s and record_id in (select record_id from outbox"
            " where workspace = %s order by created desc offset %s)", (ws, ws, MAX_PENDING))
        audit(con, ws, "sealed", f"Record {str(record_id)[:8]} encrypted on the device")
        online = con.execute("select online from workspace where id = %s", (ws,)).fetchone()["online"]
    if online:
        flush(ws)
    return str(record_id)


def ingest(con, ws: str, record_id, nonce: bytes, ciphertext: bytes) -> str:
    """The cloud side: open, check, store once."""
    short = str(record_id)[:8]
    record = sealed.unseal(nonce, ciphertext, context(ws, record_id))
    if record is None:
        audit(con, ws, "rejected", f"Record {short} failed the integrity check. Nothing stored.")
        return "rejected"
    stored = con.execute(
        "insert into course_session (workspace, record_id, patient, number, pulses, planned_pulses, pauses,"
        " max_offset_mm, outcome, phq9) select %(ws)s, %(id)s, %(patient)s,"
        " 1 + count(*), %(pulses)s, %(planned)s, %(pauses)s, %(max_offset_mm)s, %(outcome)s, %(phq9)s"
        " from course_session where workspace = %(ws)s and patient = %(patient)s"
        " on conflict do nothing returning number", {"ws": ws, "id": record_id, **record}).fetchone()
    if stored is None:
        audit(con, ws, "duplicate", f"Record {short} already stored. Not counted twice.")
        return "duplicate"
    audit(con, ws, "stored", f"Record {short}: {record['patient']} session {stored['number']}")
    return "stored"


def flush(ws: str) -> int:
    with connect() as con:
        # Locks the workspace so two uploads cannot number the same session.
        con.execute("select 1 from workspace where id = %s for update", (ws,))
        rows = con.execute("select record_id, nonce, ciphertext from outbox where workspace = %s and sent is null"
                           " order by created", (ws,)).fetchall()
        for row in rows:
            ingest(con, ws, row["record_id"], bytes(row["nonce"]), bytes(row["ciphertext"]))
            con.execute("update outbox set sent = now() where workspace = %s and record_id = %s",
                        (ws, row["record_id"]))
    return len(rows)


def set_online(ws: str, online: bool) -> None:
    with connect() as con:
        con.execute("update workspace set online = %s where id = %s", (online, ws))
        audit(con, ws, "network", "Clinic internet on" if online else "Clinic internet off")
    if online:
        flush(ws)


def replay(ws: str, record_id: str, tamper: bool) -> str | None:
    with connect() as con:
        con.execute("select 1 from workspace where id = %s for update", (ws,))
        row = con.execute("select nonce, ciphertext from outbox where workspace = %s and record_id = %s"
                          " and sent is not null", (ws, record_id)).fetchone()
        if row is None:
            return None
        ciphertext = bytearray(row["ciphertext"])
        if tamper:
            ciphertext[0] ^= 1
        return ingest(con, ws, uuid.UUID(record_id), bytes(row["nonce"]), bytes(ciphertext))


def sync_view(ws: str) -> dict:
    with connect() as con:
        online = con.execute("select online from workspace where id = %s", (ws,)).fetchone()["online"]
        records = con.execute(
            "select record_id::text as id, octet_length(ciphertext) as bytes,"
            " encode(substring(ciphertext from 1 for 24), 'hex') as preview, sent is not null as sent"
            " from outbox where workspace = %s order by created desc", (ws,)).fetchall()
        log = con.execute("select event, detail, to_char(at at time zone 'utc', 'HH24:MI:SS') as at from audit"
                          " where workspace = %s order by id desc limit 20", (ws,)).fetchall()
    return {"online": online, "records": records, "audit": log}
