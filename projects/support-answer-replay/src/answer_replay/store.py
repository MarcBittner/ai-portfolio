"""SQLite: published builds, approved answer versions, replay evidence, repairs, gaps and the text index."""
import json
import re
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path

from .answers import parse, text_digest, write
from .library import read_map
from .models import Answer, AppMap, Judgement

SCHEMA = """
CREATE TABLE IF NOT EXISTS builds (position INTEGER PRIMARY KEY, build TEXT UNIQUE, map TEXT, map_hash TEXT,
  published_at TEXT);
CREATE TABLE IF NOT EXISTS versions (answer TEXT, version INTEGER, text TEXT, text_hash TEXT, approved_by TEXT,
  approved_at TEXT, approved_for TEXT, written_by TEXT, repair TEXT UNIQUE, PRIMARY KEY (answer, version));
CREATE TABLE IF NOT EXISTS evidence (answer TEXT, version INTEGER, build TEXT, facts TEXT, outcome TEXT, verdict TEXT,
  screens TEXT, map_hash TEXT, text_hash TEXT, replayed_at TEXT, PRIMARY KEY (answer, version, build, facts));
CREATE TABLE IF NOT EXISTS repairs (id TEXT PRIMARY KEY, answer TEXT, status TEXT, created_at TEXT);
CREATE UNIQUE INDEX IF NOT EXISTS one_waiting ON repairs (answer) WHERE status = 'waiting';
CREATE TABLE IF NOT EXISTS gaps (id INTEGER PRIMARY KEY, question TEXT, build TEXT, reason TEXT, at TEXT);
CREATE VIRTUAL TABLE IF NOT EXISTS words USING fts5 (answer UNINDEXED, title, says, steps, tokenize = 'porter');
"""
TABLES = ("builds", "versions", "evidence", "repairs", "gaps", "words")
KEEP_GAPS = 50
STOP = frozenset(re.findall(r"\w+", """
a an the i im my me we our you your he she it its is are am be been was were do does did done can could would should will
to of for from in on at by with and or but so if as that this these those there here how what when where who why which
please help want need like get got have has had not no dont one s t m ve re d ll about into up out off
"""))


def now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


class Refusal(Exception):
    """A request that conflicts with what is stored. Nothing was changed."""


class Store:
    def __init__(self, path: Path):
        self.path = path
        self._maps: dict[str, AppMap] = {}
        with self.write() as c:
            c.execute("SELECT 1")
        with self.read() as c:
            c.execute("PRAGMA journal_mode = WAL")
            c.executescript(SCHEMA)

    @contextmanager
    def read(self) -> Iterator[sqlite3.Connection]:
        c = sqlite3.connect(self.path, timeout=10, isolation_level=None)
        c.row_factory = sqlite3.Row
        try:
            yield c
        finally:
            c.close()

    @contextmanager
    def write(self) -> Iterator[sqlite3.Connection]:
        with self.read() as c:
            c.execute("BEGIN IMMEDIATE")
            try:
                yield c
            except BaseException:
                c.execute("ROLLBACK")
                raise
            c.execute("COMMIT")

    def clear(self, c: sqlite3.Connection) -> None:
        for t in TABLES:
            c.execute(f"DELETE FROM {t}")

    def add_build(self, c: sqlite3.Connection, m: AppMap) -> None:
        if c.execute("SELECT 1 FROM builds WHERE build = ?", (m.build,)).fetchone():
            raise Refusal(f"Build {m.build} is already published")
        c.execute("INSERT INTO builds (build, map, map_hash, published_at) VALUES (?,?,?,?)",
                  (m.build, m.model_dump_json(), m.digest(), now()))

    def builds(self, c: sqlite3.Connection) -> list[sqlite3.Row]:
        return c.execute("SELECT position, build, map_hash, published_at FROM builds ORDER BY position").fetchall()

    def map(self, c: sqlite3.Connection, build: str) -> AppMap:
        row = c.execute("SELECT map, map_hash FROM builds WHERE build = ?", (build,)).fetchone()
        if row is None:
            raise KeyError(build)
        if row["map_hash"] not in self._maps:
            self._maps[row["map_hash"]] = read_map(row["map"], build)
        return self._maps[row["map_hash"]]

    def add_version(self, c: sqlite3.Connection, a: Answer, by: str, build: str, written_by: str,
                    repair: str | None = None) -> int:
        version = c.execute("SELECT coalesce(max(version), 0) + 1 FROM versions WHERE answer = ?", (a.id,)).fetchone()[0]
        c.execute("INSERT INTO versions VALUES (?,?,?,?,?,?,?,?,?)",
                  (a.id, version, write(a), text_digest(a), by, now(), build, written_by, repair))
        c.execute("DELETE FROM words WHERE answer = ?", (a.id,))
        c.execute("INSERT INTO words VALUES (?,?,?,?)",
                  (a.id, a.title, " | ".join(a.customers_say), " ".join(a.controls())))
        return version

    def versions(self, c: sqlite3.Connection, answer: str | None = None) -> list[dict]:
        rows = c.execute("SELECT v.*, b.position FROM versions v LEFT JOIN builds b ON b.build = v.approved_for "
                         "WHERE ? IS NULL OR v.answer = ? ORDER BY v.answer, v.version", (answer, answer)).fetchall()
        return [{**dict(r), "parsed": parse(r["text"])} for r in rows]

    def add_evidence(self, c: sqlite3.Connection, version: dict, m: AppMap, j: Judgement) -> None:
        at, digest = now(), m.digest()
        c.executemany("INSERT OR REPLACE INTO evidence VALUES (?,?,?,?,?,?,?,?,?,?)", [
            (version["answer"], version["version"], m.build, json.dumps(r.facts, sort_keys=True), r.outcome, r.verdict,
             json.dumps(sorted({f.screen for f in r.frames} - {m.start})), digest, version["text_hash"], at)
            for r in j.runs])

    def evidence(self, c: sqlite3.Connection, build: str) -> list[dict]:
        rows = c.execute("SELECT e.*, v.approved_by, v.approved_at, v.approved_for, v.text, v.written_by FROM evidence e "
                         "JOIN versions v USING (answer, version) WHERE e.build = ? ORDER BY answer, version DESC",
                         (build,)).fetchall()
        return [{**dict(r), "facts": json.loads(r["facts"]), "screens": json.loads(r["screens"])} for r in rows]

    def text_search(self, c: sqlite3.Connection, question: str) -> dict[str, float]:
        """BM25 over title, customer phrasings and control names. Higher is closer."""
        terms = [t for t in re.findall(r"[a-z0-9]+", question.casefold().replace("’", "").replace("'", ""))
                 if t not in STOP]
        if not terms:
            return {}
        query = " OR ".join(f'"{t}"' for t in dict.fromkeys(terms[:40]))
        rows = c.execute("SELECT answer, -bm25(words, 0, 2.0, 2.0, 1.0) AS score FROM words WHERE words MATCH ? "
                         "ORDER BY score DESC, answer LIMIT 20", (query,)).fetchall()
        return {r["answer"]: r["score"] for r in rows}

    def add_gap(self, question: str, build: str, reason: str) -> None:
        with self.write() as c:
            c.execute("INSERT INTO gaps (question, build, reason, at) VALUES (?,?,?,?)", (question, build, reason, now()))
            c.execute("DELETE FROM gaps WHERE id <= (SELECT max(id) FROM gaps) - ?", (KEEP_GAPS,))

    def gaps(self, c: sqlite3.Connection) -> list[dict]:
        return [dict(r) for r in c.execute("SELECT * FROM gaps ORDER BY id DESC")]
