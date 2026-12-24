"""Runs a load rule in throwaway DuckDB databases, six ways, and compares each result with the agreement.

The agreement is worked out here in plain Python, apart from the SQL under test: for each record the highest
source version counts, and a record whose highest version is a delete is gone.
"""

import re
import threading
import time
from collections import Counter
from pathlib import Path

import duckdb

from . import feeds, sample

SQL = Path(__file__).parent / "sql"
TABLES, ANSWERS = (SQL / "tables.sql").read_text(), (SQL / "batch_answers.sql").read_text()
SECONDS = 6.0
MAX_EVENTS = 40_000
COLS = ", ".join(feeds.COLUMNS)
WRITES = {
    duckdb.StatementType.INSERT,
    duckdb.StatementType.UPDATE,
    duckdb.StatementType.DELETE,
    duckdb.StatementType.MERGE_INTO,
}
RUNS = (
    ("once", "Normal run", "Tonight's files, once, in the order they came"),
    ("twice", "Retry after success", "The same files loaded a second time"),
    ("crash", "Crash and restart", "Stopped halfway through the rows, then started again"),
    ("reversed", "Out of order", "Tonight's files in the opposite order"),
    ("backfill", "Backfill of old files", "Tonight's files, then all earlier files once more"),
    ("rebuild", "Rebuild from nothing", "An empty table, then every file since the first"),
)
_slots = threading.BoundedSemaphore(2)


class RuleError(Exception):
    pass


class Busy(Exception):
    pass


def agreement(rows: list[dict]) -> dict:
    best = {}
    for r in rows:
        key = (r["feed"], r["record_id"])
        if key not in best or r["version"] > best[key]["version"]:
            best[key] = r
    return best


def check_rule(con, sql: str) -> list[str]:
    try:
        statements = con.extract_statements(sql)
    except duckdb.Error as e:
        raise RuleError(short(e)) from None
    if not statements:
        raise RuleError("The load rule is empty.")
    for s in statements:
        if s.type not in WRITES:
            raise RuleError("A load rule may only use INSERT, UPDATE, DELETE or MERGE.")
        if re.search(r"\b(staged|baseline)\b", s.query, re.I):
            raise RuleError("A load rule may use only events and incoming.")
    return [s.query for s in statements]


def short(e: Exception) -> str:
    text = str(e).split("\n\nLINE")[0].split("\nLINE")[0].strip()
    if isinstance(e, duckdb.InterruptException):
        return f"The load rule ran too long. It was stopped after {SECONDS:g} seconds."
    if isinstance(e, duckdb.OutOfMemoryException):
        return "The load rule needed too much memory and was stopped."
    return text[:300]


class Bench:
    """One in-memory database that cannot read or write anything outside itself."""

    def __init__(self, sql: str, files: list[list[dict]], baseline: list[dict]):
        self.con = duckdb.connect(":memory:", config={"memory_limit": "48MB", "threads": 1})
        self.con.execute("SET temp_directory = ''")
        self.con.execute("SET autoinstall_known_extensions = false; SET autoload_known_extensions = false")
        self.con.execute(TABLES)
        self.deadline = time.monotonic() + SECONDS
        self._insert("baseline", COLS, [[r[c] for c in feeds.COLUMNS] for r in baseline])
        self._insert(
            "staged",
            f"file_no, {COLS}",
            [[n, *(r[c] for c in feeds.COLUMNS)] for n, rows in enumerate(files) for r in rows],
        )
        self.con.execute("SET enable_external_access = false; SET lock_configuration = true")
        self.statements = check_rule(self.con, sql) if sql else []

    def _insert(self, table, cols, rows):
        marks = "(" + ",".join("?" * (cols.count(",") + 1)) + ")"
        for i in range(0, len(rows), 200):
            part = rows[i : i + 200]
            self.con.execute(
                f"INSERT INTO {table} ({cols}) VALUES " + ",".join([marks] * len(part)), [v for r in part for v in r]
            )

    def start(self, from_empty: bool):
        self.con.execute("DELETE FROM events")
        if not from_empty:
            self.con.execute("INSERT INTO events FROM baseline")

    def load(self, file_no: int, only_rows: int | None = None):
        self.con.execute("DELETE FROM incoming")
        self.con.execute(
            f"INSERT INTO incoming SELECT {COLS} FROM staged WHERE file_no = ? ORDER BY src_row "
            + (f"LIMIT {int(only_rows)}" if only_rows is not None else ""),
            [file_no],
        )
        left = self.deadline - time.monotonic()
        timer = threading.Timer(max(left, 0.001), self.con.interrupt)
        timer.start()
        try:
            for s in self.statements:
                self.con.execute(s)
            if self.con.execute("SELECT count(*) FROM events").fetchone()[0] > MAX_EVENTS:
                raise RuleError("The load rule wrote too many rows and was stopped.")
        except duckdb.Error as e:
            raise RuleError(short(e)) from None
        finally:
            timer.cancel()

    def events(self) -> list[dict]:
        rows = self.con.execute(f"SELECT {COLS} FROM events LIMIT {MAX_EVENTS}").fetchall()
        return [dict(zip(feeds.COLUMNS, r, strict=True)) for r in rows]

    def answers(self) -> dict:
        rows = self.con.execute(ANSWERS).fetchall()
        return {b: {"answer": a, "product": p, "complaints": n} for b, p, n, a in rows}

    def answers_for(self, rows: list[dict]) -> dict:
        self.con.execute("DELETE FROM events")
        self._insert("events", COLS, [[r[c] for c in feeds.COLUMNS] for r in rows])
        return self.answers()


def compare(got: list[dict], want: dict) -> list[dict]:
    """Every record that does not match the agreement, with what is wrong about it."""
    live, marked = {}, {}
    for r in got:
        (marked if r["is_deleted"] else live).setdefault((r["feed"], r["record_id"]), []).append(r)
    wrong = []

    def add(key, problem, have, should):
        wrong.append({"feed": key[0], "record_id": key[1], "problem": problem, "have": have, "should": should})

    for key, w in want.items():
        rows, says = live.get(key, []), feeds.describe(w)
        if w["is_deleted"]:
            if rows:
                add(key, "Deleted record is back", feeds.describe(rows[0]), "gone")
            elif any(
                m[c] is not None for m in marked.get(key, []) for c in ("batch_id", "happened_at", "label", "amount")
            ):
                add(
                    key,
                    "Deleted, but its details are still stored",
                    feeds.describe(marked[key][0] | {"is_deleted": False}),
                    "blank",
                )
        elif not rows:
            add(key, "Missing", "nothing", says)
        elif len(rows) > 1:
            add(key, f"Stored {len(rows)} times", feeds.describe(rows[0]), says)
        elif rows[0]["version"] != w["version"]:
            add(
                key,
                "Older version kept" if (rows[0]["version"] or 0) < w["version"] else "Version was never sent",
                f"version {rows[0]['version']}: {feeds.describe(rows[0])}",
                f"version {w['version']}: {says}",
            )
        elif feeds.content(rows[0]) != feeds.content(w):
            add(key, "Details differ", feeds.describe(rows[0]), says)
    for key, rows in live.items():
        if key not in want:
            add((str(key[0]), str(key[1])), "Never sent by a source", feeds.describe(rows[0]), "nothing")
    return wrong


def play(bench: Bench, run_id: str, earlier: range, tonight: range, sizes: list[int]):
    bench.start(from_empty=run_id == "rebuild")
    if run_id == "rebuild":
        plan = [*earlier, *tonight]
    elif run_id == "twice":
        plan = [*tonight, *tonight]
    elif run_id == "reversed":
        plan = [*reversed(tonight)]
    elif run_id == "backfill":
        plan = [*tonight, *earlier]
    else:
        plan = [*tonight]
    if run_id == "crash":
        left = sum(sizes[n] for n in tonight) // 2
        for n in tonight:
            if left <= 0:
                break
            bench.load(n, min(left, sizes[n]))
            left -= sizes[n]
    for n in plan:
        bench.load(n)


def receipt(before: list[dict], after: list[dict]) -> dict:
    def view(rows):
        return Counter(
            (r["feed"], r["record_id"], r["version"], *feeds.content(r)) for r in rows if not r["is_deleted"]
        )

    old, new = view(before), view(after)
    gone, came = old - new, new - old
    changed = {k[:2] for k in gone} & {k[:2] for k in came}
    return {
        "added": sum(1 for k in came.elements() if k[:2] not in changed),
        "changed": len(changed),
        "deleted": sum(1 for k in gone.elements() if k[:2] not in changed),
        "same": sum((old & new).values()),
    }


def lifecycles(rows: list[dict]) -> dict:
    out = {}
    order = {"order": 0, "filled": 1, "lab test": 2, "shipped": 3, "complaint": 4}
    for r in sorted(
        (r for r in rows if not r["is_deleted"] and r["batch_id"] and r["happened_at"]),
        key=lambda r: (r["happened_at"], order.get(r["kind"], 9)),
    ):
        over = r["amount"] is not None and r["limit_max"] is not None and r["amount"] > r["limit_max"]
        out.setdefault(r["batch_id"], []).append(
            {
                "record_id": r["record_id"],
                "version": r["version"],
                "feed": feeds.FEEDS.get(r["feed"], {}).get("label", ""),
                "kind": r["kind"],
                "at": f"{r['happened_at']:%Y-%m-%d}",
                "label": r["label"],
                "amount": r["amount"],
                "limit": r["limit_max"],
                "unit": r["unit"],
                "over": over,
                "source": f"{r['src_file']} line {r['src_row']}",
            }
        )
    return out


def gaps(answers: dict, findings: list[dict]) -> dict:
    """A feed that sent nothing, or has rows held back, can hide a step. The answers it could change say so."""
    why = {}
    for f in findings:
        feed, chosen = f["id"].split(":")[1], f["chosen"]
        if f["kind"] == "empty":
            why[feed] = "sent nothing tonight"
        elif f["kind"] in ("rows", "conflict") or (
            f["kind"] in ("renamed", "unmatched") and chosen in (None, "hold", "none")
        ):
            why[feed] = "has rows held back"
    waiting, passed = ("Filled, waiting for the lab", "Shipped, lab result missing"), "Tests passed, not shipped"
    effects = {
        "filling": ("The filling line", ("Planned",), "it may be filled already"),
        "lab": ("The lab", waiting, "a result may be missing"),
        "coldstore": ("The cold-store logger", (passed, "Hold, lab test failed"), "it may have shipped already"),
    }
    if why.get("lab") == "has rows held back":
        seen = (*waiting, passed, "Shipped, tests passed")
        effects["lab"] = ("The lab", seen, "a result may be missing or out of date")
    return {
        b: [f"{who} {why[f]}, so {then}." for f, (who, hit, then) in effects.items() if f in why and a["answer"] in hit]
        for b, a in answers.items()
    }


def rehearse(files: list[dict], sql: str, decisions: dict, loaded: bool = False) -> dict:
    if not _slots.acquire(timeout=15):
        raise Busy
    try:
        return _rehearse(files, sql, decisions, loaded)
    finally:
        _slots.release()


def _rehearse(files, sql, decisions, loaded) -> dict:
    past_files = sample.earlier()
    read = feeds.read(files, past_files, decisions)
    past, new = read["earlier"], read["tonight"]
    history = [r for rows in past for r in rows]
    want_before = agreement(history)
    want = agreement(history + [r for rows in new for r in rows])
    baseline = list((want if loaded else want_before).values())
    batches = [*past, *new]
    sizes = [len(b) for b in batches]
    earlier, tonight = range(len(past)), range(len(past), len(batches))

    runs, error, after_rows, after, should = [], "", None, {}, {}
    bench = None
    try:
        bench = Bench("", batches, baseline)
        before = bench.answers_for(baseline)
        should = bench.answers_for(list(want.values()))
        bench.statements = check_rule(bench.con, sql)
        for run_id, name, about in RUNS:
            play(bench, run_id, earlier, tonight, sizes)
            got = bench.events()
            wrong = compare(got, want)
            if run_id == "once":
                after_rows, after = got, bench.answers()
            told = bench.answers()
            answers_wrong = sorted(b for b in {*should, *told} if should.get(b) != told.get(b))
            runs.append(
                {
                    "id": run_id,
                    "name": name,
                    "about": about,
                    "wrong": len(wrong),
                    "records": wrong[:50],
                    "answers_wrong": answers_wrong,
                }
            )
    except RuleError as e:
        error = str(e)
    except duckdb.Error as e:
        error = short(e)
    finally:
        if bench:
            bench.con.close()

    findings = read["findings"]
    open_count = sum(f["chosen"] is None for f in findings)
    failing = sum(r["wrong"] > 0 for r in runs)
    hidden, now_gaps = gaps(after, findings), gaps(should, findings)
    life_before, life_after = lifecycles(baseline), lifecycles(after_rows or [])
    rows = []
    for b in sorted({*before, *after, *should}):
        known = after.get(b) or before.get(b) or should.get(b)
        rows.append(
            {
                "batch_id": b,
                "product": known["product"],
                "before": before.get(b),
                "after": after.get(b),
                "should": should.get(b),
                "gaps": hidden.get(b) or now_gaps.get(b) or [],
                "events_before": life_before.get(b, []),
                "events_after": life_after.get(b, []),
            }
        )
    return {
        "can_load": not error and not failing and not open_count,
        "rule_error": error,
        "runs": runs,
        "runs_failing": failing,
        "findings": findings,
        "open": open_count,
        "files": read["files"],
        "batches": rows,
        "receipt": receipt(baseline, after_rows) if after_rows is not None else None,
    }
