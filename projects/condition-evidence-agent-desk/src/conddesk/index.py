"""Ingestion: parse each source shape, clean it, store one row per line and index it for retrieval."""
import re
import sqlite3
from datetime import date

from .records import LAB_FEED, MED_LISTS, NOTES, PATIENTS

LAB_NAMES = {"egfr": "egfr", "egfr (ckd-epi)": "egfr", "hba1c": "a1c", "a1c": "a1c", "hemoglobin a1c": "a1c",
             "bnp": "bnp"}


def build() -> tuple[sqlite3.Connection, dict]:
    db = sqlite3.connect(":memory:", check_same_thread=False)
    db.row_factory = sqlite3.Row
    db.executescript("""
        CREATE TABLE chunk (id TEXT PRIMARY KEY, practice TEXT, patient TEXT, day TEXT, source TEXT, text TEXT);
        CREATE TABLE lab (chunk TEXT, patient TEXT, day TEXT, test TEXT, value REAL, unit TEXT);
        CREATE VIRTUAL TABLE chunk_fts USING fts5(text, id UNINDEXED, tokenize='porter');
    """)
    practice = {p["id"]: p["practice"] for p in PATIENTS}
    stats = {"documents": 0, "lines": 0, "lab_rows": 0, "duplicates_dropped": 0}
    count: dict[str, int] = {}

    def add(patient: str, day: str, source: str, text: str) -> str:
        count[patient] = count.get(patient, 0) + 1
        cid = f"{patient}-{count[patient]:02d}"
        db.execute("INSERT INTO chunk VALUES (?,?,?,?,?,?)", (cid, practice[patient], patient, day, source, text))
        db.execute("INSERT INTO chunk_fts (text, id) VALUES (?,?)", (text, cid))
        stats["lines"] += 1
        return cid

    for patient, day, source, body in NOTES:
        stats["documents"] += 1
        for line in filter(None, (x.strip() for x in body.splitlines())):
            add(patient, day, source, line)
    seen = set()
    for row in LAB_FEED.splitlines():
        day, patient, raw, value, unit = row.split(",")
        key = (day, patient, LAB_NAMES[raw.lower()], value)
        if key in seen:
            stats["duplicates_dropped"] += 1
            continue
        seen.add(key)
        date.fromisoformat(day)
        cid = add(patient, day, "Lab result", f"{key[2].upper()} {value} {unit} (sent as {raw})")
        db.execute("INSERT INTO lab VALUES (?,?,?,?,?,?)", (cid, patient, day, key[2], float(value), unit))
        stats["lab_rows"] += 1
    for patient, day, meds in MED_LISTS:
        stats["documents"] += 1
        for med in meds:
            add(patient, day, "Medication list", med)
    db.commit()
    return db, stats


def search(db: sqlite3.Connection, practice: str, patient: str, query: str, limit: int = 5) -> list[dict]:
    words = re.findall(r"[a-z0-9]+", query.lower())
    if not words:
        return []
    match = " OR ".join(f'"{w}"' for w in words)
    rows = db.execute(
        "SELECT c.id, c.day, c.source, c.text FROM chunk_fts f JOIN chunk c ON c.id = f.id "
        "WHERE chunk_fts MATCH ? AND c.practice = ? AND c.patient = ? ORDER BY bm25(chunk_fts), c.day DESC LIMIT ?",
        (match, practice, patient, limit)).fetchall()
    return [dict(r) for r in rows]


def redact(text: str, patient: dict) -> str:
    first, last = patient["name"].split(" ", 1)
    for value, tag in ((patient["name"], "[PATIENT]"), (first, "[PATIENT]"), (last, "[PATIENT]"),
                       (patient["mrn"], "[MRN]"), (patient["dob"], "[DOB]"), (patient["phone"], "[PHONE]")):
        text = re.sub(rf"\b{re.escape(value)}\b", tag, text)
    return text
