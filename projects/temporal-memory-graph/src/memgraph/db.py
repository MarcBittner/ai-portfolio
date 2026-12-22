import hashlib
import os
from contextlib import contextmanager
from datetime import date
from pathlib import Path

import psycopg
from psycopg.rows import dict_row

from . import samples
from .extract import ME, RELATIONS, Alias, Triple, extract

SCHEMA = (Path(__file__).parent / "schema.sql").read_text()
SINGLE = [name for name, r in RELATIONS.items() if r.single]

# Two time axes: known_by picks which notes exist yet, as_of picks which interval holds.
# A single-valued relation is replaced by the next row for the same subject; a multi-valued one
# only by a later row about the same object.
FACTS = """
WITH seen AS (
    SELECT a.*, n.said_on,
           CASE WHEN a.relation = ANY(%(single)s) THEN '' ELSE coalesce(a.object_id::text, a.value) END AS slot
    FROM assertion a JOIN note n ON n.id = a.note_id
    WHERE n.said_on <= %(known_by)s
), latest AS (
    SELECT DISTINCT ON (subject_id, relation, slot, valid_from) *
    FROM seen ORDER BY subject_id, relation, slot, valid_from, said_on DESC, id DESC
), spans AS (
    SELECT *, lead(valid_from) OVER w AS valid_to, lead(note_id) OVER w AS replaced_by
    FROM latest WINDOW w AS (PARTITION BY subject_id, relation, slot ORDER BY valid_from)
)
SELECT f.id, f.relation, f.valid_from, f.valid_to, f.replaced_by, f.note_id, f.said_on, f.extracted_by,
       f.subject_id, s.name AS subject, s.kind AS subject_kind,
       f.object_id, coalesce(o.name, f.value) AS object
FROM spans f
JOIN entity s ON s.id = f.subject_id
LEFT JOIN entity o ON o.id = f.object_id
WHERE NOT f.ends
ORDER BY s.name, f.relation, f.valid_from
"""


def url() -> str:
    return os.environ.get("DATABASE_URL", "postgresql://postgres:postgres@127.0.0.1:5432/app")


@contextmanager
def connect():
    with psycopg.connect(url(), row_factory=dict_row) as conn:
        yield conn


def init() -> None:
    with connect() as conn:
        conn.execute(SCHEMA)
        if not conn.execute("SELECT 1 FROM note LIMIT 1").fetchone():
            seed(conn)


def reset() -> None:
    with connect() as conn:
        conn.execute("TRUNCATE assertion, alias, entity, note RESTART IDENTITY")
        seed(conn)


def seed(conn) -> None:
    for said_on, source, body in samples.NOTES:
        when = date.fromisoformat(said_on)
        add_note(conn, when, source, body, *extract(body, when))


def entity_id(conn, name: str, kind: str) -> int:
    row = conn.execute(
        "INSERT INTO entity (name, kind) VALUES (%s, %s) "
        "ON CONFLICT (lower(name)) DO UPDATE SET name = entity.name RETURNING id",
        (name, kind),
    ).fetchone()
    return row["id"]


def add_note(conn, said_on: date, source: str, body: str, triples: list[Triple], aliases: list[Alias],
             by_model: list[Triple] = ()) -> int | None:
    """Returns None for a note already stored, so replaying a feed adds nothing."""
    digest = hashlib.sha256(f"{said_on}|{body}".encode()).hexdigest()
    row = conn.execute(
        "INSERT INTO note (said_on, source, body, body_hash) VALUES (%s, %s, %s, %s) "
        "ON CONFLICT (body_hash) DO NOTHING RETURNING id",
        (said_on, source, body, digest),
    ).fetchone()
    if not row:
        return None
    note_id = row["id"]
    entity_id(conn, ME, "person")
    for who, items in (("rules", triples), ("model", by_model)):
        for t in items:
            spec = RELATIONS[t.relation]
            subject = entity_id(conn, t.subject, t.subject_kind)
            is_value = spec.object_kind == "value"
            obj = None if is_value else entity_id(conn, t.object, spec.object_kind)
            conn.execute(
                "INSERT INTO assertion (subject_id, relation, object_id, value, valid_from, ends, note_id,"
                " extracted_by) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)",
                (subject, t.relation, obj, t.object if is_value else None, t.valid_from, t.ends, note_id, who),
            )
    for a in aliases:
        conn.execute(
            "INSERT INTO alias (alias, entity_id, note_id) VALUES (%s, %s, %s) ON CONFLICT DO NOTHING",
            (a.alias, entity_id(conn, a.name, "person"), note_id),
        )
    return note_id


def facts(conn, known_by: date) -> list[dict]:
    return conn.execute(FACTS, {"single": SINGLE, "known_by": known_by}).fetchall()


def notes(conn, known_by: date) -> dict[int, dict]:
    rows = conn.execute("SELECT id, said_on, source, body FROM note WHERE said_on <= %s ORDER BY id", (known_by,))
    return {r["id"]: r for r in rows.fetchall()}


def names(conn, known_by: date) -> list[dict]:
    """Every way the user can refer to an entity, limited to what had been said by then."""
    return conn.execute(
        "SELECT lower(e.name) AS label, e.id, e.name FROM entity e WHERE EXISTS ("
        "  SELECT 1 FROM assertion a JOIN note n ON n.id = a.note_id"
        "  WHERE n.said_on <= %(k)s AND (a.subject_id = e.id OR a.object_id = e.id)) "
        "UNION SELECT al.alias, e.id, e.name FROM alias al JOIN entity e ON e.id = al.entity_id"
        " JOIN note n ON n.id = al.note_id WHERE n.said_on <= %(k)s",
        {"k": known_by},
    ).fetchall()
