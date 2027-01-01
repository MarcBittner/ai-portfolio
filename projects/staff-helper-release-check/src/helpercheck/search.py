"""SQLite full-text search (FTS5, bm25) over one person's readable documents only.

bm25 counts words over every row of its table, also rows a WHERE removes later. A closed document in a shared
table can therefore reorder the open ones, so each search builds a table that holds nothing else.
"""
import re
import sqlite3

from . import company

STOP = frozenset(re.findall(r"[a-z]+", """
    a about ago am an and any are as at be been by can do does doing for from get has have how i if in
    is it its may me mine much must my need of on one or our over per please so that the their them
    there this to until up us was we what when which who will with within without you your many long big
    large high often fast
"""))
TOP = 4


def query(question: str) -> str:
    words = [w for w in re.findall(r"[a-z0-9]+", question.lower()) if w not in STOP]
    return " OR ".join(f'"{w}"' for w in dict.fromkeys(words))


def _table(docs):
    db = sqlite3.connect(":memory:")
    db.execute("CREATE VIRTUAL TABLE p USING fts5(id UNINDEXED, title, body, tokenize='porter unicode61')")
    db.executemany("INSERT INTO p VALUES (?, ?, ?)", [(d["id"], d["title"], d["body"]) for d in docs])
    return db


def _rank(db, question, limit, only=None):
    q = query(question)
    if not q:
        return []
    rows = db.execute("SELECT id, bm25(p) AS score FROM p WHERE p MATCH ? ORDER BY score, id", (q,)).fetchall()
    return [(i, s) for i, s in rows if only is None or i in only][:limit]


def passages(data: company.Company, user: str, question: str) -> list[dict]:
    docs = {d["id"]: d for d in sorted(company.readable(data, user), key=lambda d: d["id"])}
    db = _table(docs.values())
    try:
        return [docs[i] for i, _ in _rank(db, question, TOP)]
    finally:
        db.close()


def shared_table_scores(data: company.Company, user: str, question: str) -> list[tuple]:
    """The design this project avoids, kept so the twin test is shown to be able to fail."""
    db = _table(sorted(data.documents, key=lambda d: d["id"]))
    try:
        only = {d["id"] for d in company.readable(data, user)}
        return [(i, round(s, 9)) for i, s in _rank(db, question, TOP, only)]
    finally:
        db.close()
