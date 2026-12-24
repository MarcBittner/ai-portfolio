"""The live catalog in SQLite. A release is one transaction and keeps the state before it."""

import json
import os
import sqlite3
import tempfile
import threading
from contextlib import contextmanager
from datetime import UTC, datetime
from hashlib import sha256
from pathlib import Path

from . import connectors, samples
from .rules import Policy, Record, access_of, doi_of

LOCK = threading.RLock()
_folder = None


def folder() -> Path:
    global _folder
    if _folder is None:
        _folder = Path(tempfile.mkdtemp(prefix="harvestdesk-"))
    return _folder


@contextmanager
def transaction():
    with LOCK:
        db = sqlite3.connect(folder() / "catalog.db", isolation_level=None)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys = ON")
        try:
            db.execute("BEGIN IMMEDIATE")
            yield db
            db.execute("COMMIT")
        except BaseException:
            if db.in_transaction:
                db.execute("ROLLBACK")
            raise
        finally:
            db.close()


def new_id(source, key) -> str:
    return "cat-" + sha256(f"{source}|{key}".encode()).hexdigest()[:8]


def reset():
    """Builds the source systems and last night's catalog. Sample files are written once per process."""
    with LOCK:
        data, base = samples.build(), folder()
        if not (base / "bucket").exists():
            connectors.write_drop(base / "bucket/planetary" / samples.TONIGHT, data["planetary"][1])
            connectors.write_database(base / "innovation.db", data["innovation"][1], samples.WITHDRAWN["innovation"])
        (base / "catalog.db").unlink(missing_ok=True)
        with transaction() as db:
            for statement in (Path(__file__).parent / "schema.sql").read_text().split(";\n"):
                if statement.strip():
                    db.execute(statement)
            db.execute("INSERT INTO policy VALUES (1, ?, ?)", (Policy.nights, Policy.limit_percent))
            for sid, (name, connector) in samples.SOURCES.items():
                db.execute("INSERT INTO source VALUES (?,?,?)", (sid, name, connector))
                live = data[sid][0]
                for n, body in enumerate(live):
                    write(db, sid, new_id(sid, body["identifier"]), {
                        "source_key": body["identifier"], "state": "live", "access": access_of(body), "body": body,
                        "links": 3 + n * 37 % 53, "listed_on": "2030-11-02", "aliases": []})
                seen = [{"identifier": b["identifier"]} for b in live if b["identifier"] != "EO-0050"]
                save_harvest(db, sid, samples.LAST_NIGHT, connectors.Read(rows=seen, declared=len(seen)), True)


# --- records ---

def image(db, catalog_id) -> dict | None:
    row = db.execute("SELECT * FROM record WHERE catalog_id = ?", (catalog_id,)).fetchone()
    if row is None:
        return None
    aliases = db.execute("SELECT old_key FROM alias WHERE catalog_id = ? ORDER BY position", (catalog_id,))
    return {k: row[k] for k in ("source_key", "state", "access", "links", "listed_on")} | {
        "body": json.loads(row["body"]), "aliases": [a[0] for a in aliases]}


def write(db, source, catalog_id, img):
    if img is None:
        db.execute("DELETE FROM record WHERE catalog_id = ?", (catalog_id,))
        return
    db.execute("""INSERT INTO record (catalog_id, source_id, source_key, state, access, body, links, listed_on)
                  VALUES (?,?,?,?,?,?,?,?) ON CONFLICT (catalog_id) DO UPDATE SET source_key = excluded.source_key,
                  state = excluded.state, access = excluded.access, body = excluded.body""",
               (catalog_id, source, img["source_key"], img["state"], img["access"], json.dumps(img["body"]),
                img["links"], img["listed_on"]))
    db.execute("DELETE FROM alias WHERE catalog_id = ?", (catalog_id,))
    db.executemany("INSERT INTO alias VALUES (?,?,?,?)",
                   [(source, a, catalog_id, n) for n, a in enumerate(img["aliases"])])


def records(db, source) -> list[Record]:
    aliases = {}
    for a in db.execute("SELECT catalog_id, old_key FROM alias WHERE source_id = ? ORDER BY position", (source,)):
        aliases.setdefault(a["catalog_id"], []).append(a["old_key"])
    return [Record(r["catalog_id"], r["source_key"], json.loads(r["body"]), aliases.get(r["catalog_id"], []),
                   r["state"], r["links"])
            for r in db.execute("SELECT * FROM record WHERE source_id = ? ORDER BY source_key", (source,))]


def dois_elsewhere(db, source) -> dict:
    rows = db.execute("""SELECT r.body, s.name FROM record r JOIN source s ON s.id = r.source_id
                         WHERE r.source_id <> ? AND r.state = 'live'""", (source,))
    return {doi: r["name"] for r in rows if (doi := doi_of(json.loads(r["body"])))}


# --- harvests ---

def save_harvest(db, source, night, read, complete):
    db.execute("DELETE FROM harvest WHERE source_id = ? AND night = ?", (source, night))
    db.execute("INSERT INTO harvest VALUES (?,?,?,?,?,?,?)", (
        source, night, read.declared, complete, read.problem, json.dumps(read.log),
        json.dumps(read.resume) if read.resume else None))
    lines = [(r.get("identifier"), json.dumps(r), None) for r in read.rows]
    lines += [(key, None, reason) for key, reason in read.withdrawn.items()]
    db.executemany("INSERT INTO harvest_row VALUES (?,?,?,?,?,?)",
                   [(source, night, n, *line) for n, line in enumerate(lines)])


def harvest(db, source, night) -> dict | None:
    row = db.execute("SELECT * FROM harvest WHERE source_id = ? AND night = ?", (source, night)).fetchone()
    if row is None:
        return None
    lines = db.execute("SELECT * FROM harvest_row WHERE source_id = ? AND night = ? ORDER BY position",
                       (source, night)).fetchall()
    return {"declared": row["declared"], "problem": row["problem"], "log": json.loads(row["log"]),
            "resume": json.loads(row["resume"]) if row["resume"] else None,
            "rows": [json.loads(x["body"]) for x in lines if x["body"]],
            "withdrawn": {x["source_key"]: x["withdrawn_reason"] for x in lines if x["withdrawn_reason"]}}


def misses(db, source) -> dict:
    """Complete nights in a row, newest first, in which a listed record did not appear."""
    nights = [r[0] for r in db.execute(
        "SELECT night FROM harvest WHERE source_id = ? AND complete ORDER BY night DESC", (source,))]
    seen = {n: {r[0] for r in db.execute("SELECT source_key FROM harvest_row WHERE source_id = ? AND night = ?",
                                         (source, n))} for n in nights}
    out = {}
    for r in db.execute("SELECT source_key, listed_on FROM record WHERE source_id = ? AND state = 'live'", (source,)):
        count = 0
        for night in nights:
            if r["source_key"] in seen[night] or night <= r["listed_on"]:
                break
            count += 1
        out[r["source_key"]] = count
    return out


# --- releases ---

def apply(db, source, items, automatic, notes):
    """Turns plan items into the catalog's next state, and remembers the state before."""
    counts = {}
    for item in items:
        counts[item["action"]] = counts.get(item["action"], 0) + 1
    summary = ", ".join(f"{n} {LABELS[a]}" for a, n in counts.items())
    release = db.execute(
        "INSERT INTO release (source_id, automatic, made_at, summary, notes) VALUES (?,?,?,?,?)",
        (source, automatic, datetime.now(UTC).strftime("%H:%M UTC"), summary, notes)).lastrowid
    for item in items:
        action, body = item["action"], item["body"]
        cid = item["catalog_id"] or new_id(source, item["key"])
        before = image(db, cid)
        after = json.loads(json.dumps(before)) if before else {
            "source_key": item["key"], "state": "live", "links": 0, "listed_on": samples.TONIGHT, "aliases": []}
        if action == "retire":
            after["state"] = "retired"
        elif action == "takedown":
            after["access"] = after["body"]["accessLevel"] = item["access"]
            after["body"].setdefault("rights", "Access limited by the source.")
        else:
            key = item["new_key"] or item["key"]
            after["aliases"] = [a for a in dict.fromkeys([*after["aliases"], after["source_key"]]) if a != key]
            after |= {"source_key": key, "state": "live", "access": access_of(body), "body": body}
        write(db, source, cid, after)
        db.execute("INSERT INTO release_change VALUES (?,?,?,?,?)",
                   (release, cid, action, json.dumps(before) if before else None, json.dumps(after)))
    db.execute("DELETE FROM release WHERE id <= ? - 100", (release,))
    return release


LABELS = {"add": "added", "update": "updated", "rekey": "kept under a new identifier", "retire": "removed",
          "takedown": "access closed"}


def undo(db, release_id) -> tuple[int, int]:
    """Puts back every record that nothing has changed since. Returns (restored, skipped)."""
    source = db.execute("SELECT source_id FROM release WHERE id = ?", (release_id,)).fetchone()[0]
    restored = skipped = 0
    for c in db.execute("SELECT * FROM release_change WHERE release_id = ?", (release_id,)).fetchall():
        if image(db, c["catalog_id"]) != json.loads(c["after"]):
            skipped += 1
            continue
        write(db, source, c["catalog_id"], json.loads(c["before"]) if c["before"] else None)
        restored += 1
    if restored:
        db.execute("UPDATE release SET undone = 1 WHERE id = ?", (release_id,))
    return restored, skipped


def clean_up():
    global _folder
    if _folder and str(_folder).startswith(os.path.realpath(tempfile.gettempdir())):
        for path in sorted(_folder.rglob("*"), reverse=True):
            path.rmdir() if path.is_dir() else path.unlink()
        _folder.rmdir()
    _folder = None
