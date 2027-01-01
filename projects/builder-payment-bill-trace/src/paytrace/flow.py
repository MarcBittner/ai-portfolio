"""One visitor's desk: the example request, its versions, the approval, the release and the record."""

import json
import os
import sqlite3
from datetime import UTC, date, datetime
from pathlib import Path

from . import db, example, reader
from .checks import check, dollars

LOAN = "here"


class Refused(Exception):
    pass


def key(lines) -> str:
    return json.dumps(sorted(lines))


def now() -> str:
    return datetime.now(UTC).strftime("%H:%M:%S UTC")


def papers_for(choice: str) -> list[dict]:
    papers = example.papers()
    if choice == "first":
        return papers
    new = example.replacement(choice)
    return [new if p["id"] == new["id"] else p for p in papers]


def join(names: list[str]) -> str:
    return " and ".join([", ".join(names[:-1]), names[-1]] if len(names) > 1 else names)


def sentence(result: dict) -> str:
    rows = result["lines"]
    if not rows:
        return "The request could not be read: a person takes it over and nothing is paid."
    done = [r for r in rows if r["verdict"] == "released"]
    held = [r for r in rows if r["verdict"] == "hold"]
    if done and not held and result["payable"] == 0:
        return "All lines of this request have been released."
    before = (f"{len(done)} lines were released in version {done[0]['released_in']}. " if done else "")
    if not held:
        if done:
            return before + f"Pay {dollars(result['payable'])} for the {join([r['name'] for r in rows if r not in done])}."
        return f"Pay all {dollars(result['asked'])} asked for."
    why = held[0]["reasons"][0]["text"]
    tail = f"Hold the {join([r['name'] for r in held])}: "
    tail += why[0].lower() + why[1:] if why.startswith(("This", "The", "A ", "New ")) else why
    if len(held) > 1:
        tail += " Each held line says why."
    return before + f"Pay {dollars(result['payable'])} of the {dollars(result['asked_open'])} asked for. " + tail


def moved(old: dict | None, new: dict) -> str:
    if old is None:
        return ""
    before = {r["line"]: r["verdict"] for r in old["lines"]}
    changed = [r for r in new["lines"] if before[r["line"]] != r["verdict"] and r["verdict"] != "released"]
    if not changed:
        held = join([r["name"] for r in new["lines"] if r["verdict"] == "hold"])
        return f"Nothing moved: the {held} is still held." if held else "Nothing moved."
    return " ".join(
        f"What moved: {r['name']} went from {before[r['line']]} to {r['verdict']}, so {dollars(r['payable'])} "
        f"{'more' if r['verdict'] == 'pay' else 'less'} can be paid." for r in changed)


class Desk:
    def __init__(self, path):
        self.path = Path(path)
        if not self.path.exists():
            self._create()
        self.reader = db.open_reader(self.path)
        self.approver = db.open_approver(self.path)
        self.releaser = db.open_releaser(self.path)

    def _create(self):
        part = self.path.with_suffix(f".{os.getpid()}.{id(self)}.part")
        conn = db.create(part)
        case = example.case()
        case["paid"][0]["reading"] = reader.read("bill", case["paid"][0]["paper"]["text"]).fields
        db.seed(conn, case)
        conn.close()
        part.replace(self.path)

    def close(self):
        for conn in (self.reader, self.approver, self.releaser):
            conn.close()

    def _note(self, conn, who, what, version, cents):
        conn.execute("INSERT INTO record (who, at, what, version, cents) VALUES (?, ?, ?, ?, ?)",
                     (who, now(), what, version, cents))

    def _latest(self):
        return self.reader.execute("SELECT version, choice, result FROM findings WHERE loan_id = ? "
                                   "ORDER BY version DESC LIMIT 1", (LOAN,)).fetchone()

    def version_result(self, version: int) -> dict:
        row = self.reader.execute("SELECT result FROM findings WHERE loan_id = ? AND version = ?",
                                  (LOAN, version)).fetchone()
        return json.loads(row[0])

    def _run(self, choice: str, version: int, old: dict | None):
        readings = {p["id"]: reader.read(p["kind"], p["text"]) for p in papers_for(choice)}
        result = check(self.reader, LOAN, readings)
        result["sentence"] = sentence(result)
        result["moved"] = moved(old, result)
        result["reading"] = {
            "papers": len(readings), "twice": sum(r.attempts > 1 for r in readings.values()),
            "person": sum(r.fields is None for r in readings.values()),
            "seconds": round(sum(r.seconds for r in readings.values()), 1),
        }
        try:
            self.reader.execute("INSERT INTO findings VALUES (?, ?, ?, ?)", (LOAN, version, choice, json.dumps(result)))
        except sqlite3.IntegrityError:
            raise Refused("This version was made a moment ago.") from None
        counts = result["reading"]
        self._note(self.reader, "reader", f"read {counts['papers']} papers, {counts['twice']} of them twice, "
                   f"{counts['person']} given to a person", version, None)
        held = [r["name"] for r in result["lines"] if r["verdict"] == "hold"]
        self._note(self.reader, "checks", f"hold {join(held)}, the rest may be paid" if held else "nothing held",
                   version, result["payable"])

    def check(self) -> dict:
        if not self._latest():
            self._run("first", 1, None)
        return self.state()

    def send(self, choice: str) -> dict:
        """The builder's new plumbing paper makes a new version. Earlier versions stay as they were."""
        if choice not in example.CHOICES:
            raise Refused("There is no such paper.")
        latest = self._latest()
        if not latest:
            raise Refused("Check the request first.")
        if latest["choice"] != choice:
            if latest["version"] >= 20:
                raise Refused("This sample stops at 20 versions. Press Reset sample data.")
            self._run(choice, latest["version"] + 1, json.loads(latest["result"]))
        return self.state()

    def approve(self, version: int, lines: list[str]) -> dict:
        latest = self._latest()
        if not latest or latest["version"] != version:
            raise Refused("That is an older version of the request. Look at the latest one.")
        rows = json.loads(latest["result"])["lines"]
        payable = [r["line"] for r in rows if r["verdict"] == "pay"]
        if any(r["line"] in lines and r["verdict"] == "hold" for r in rows):
            raise Refused("A held line cannot be approved from here.")
        if not payable or sorted(lines) != sorted(payable):
            raise Refused("Only the lines marked pay in this version can be approved, all together.")
        try:
            self.approver.execute("INSERT INTO approval (loan_id, version, lines, at) VALUES (?, ?, ?, ?)",
                                  (LOAN, version, key(lines), now()))
        except sqlite3.IntegrityError:
            raise Refused("This version has been approved already.") from None
        cents = sum(r["payable"] for r in rows if r["line"] in lines)
        self._note(self.approver, "person", f"approved {join(sorted(lines))}", version, cents)
        self.release(version, lines)
        return self.state()

    def release(self, version: int, lines: list[str]) -> None:
        """The one step that may write a release. The database refuses it without a matching approval."""
        latest = self._latest()
        if not latest or latest["version"] != version:
            raise Refused("That is an older version of the request.")
        if not self.reader.execute("SELECT 1 FROM approval WHERE loan_id = ? AND version = ? AND lines = ?",
                                   (LOAN, version, key(lines))).fetchone():
            raise Refused("There is no approval of this version and these lines.")
        rows = [r for r in json.loads(latest["result"])["lines"] if r["line"] in lines]
        readings = {p["id"]: reader.read(p["kind"], p["text"]) for p in papers_for(latest["choice"])}
        cents = sum(r["payable"] for r in rows)
        self.releaser.execute("BEGIN IMMEDIATE")
        try:
            self.releaser.execute(
                'INSERT INTO "release" (loan_id, version, lines, cents, at) VALUES (?, ?, ?, ?, ?)',
                (LOAN, version, key(lines), cents, now()))
            for row in rows:
                self._mark_paid(row, readings)
            self._note(self.releaser, "checks", "released on paper: no bank is connected", version, cents)
            self.releaser.execute("COMMIT")
        except sqlite3.IntegrityError as exc:
            self.releaser.execute("ROLLBACK")
            raise Refused("This version has been released already." if "UNIQUE" in str(exc) else str(exc)) from None

    def _mark_paid(self, row: dict, readings: dict):
        left = row["asked_gross"]
        for pid in row["bills"]:
            bill = readings[pid].fields
            facts = db.bill_facts(bill)
            share = min(left, sum(c for _, c in facts["lines"]))
            left -= share
            db.add_paid(self.releaser, LOAN, facts, date.today().isoformat(), row["line"], share, "", bill,
                        by_release=True)

    def state(self) -> dict:
        latest = self._latest()
        record = [dict(r) for r in self.reader.execute(
            "SELECT who, at, what, version, cents FROM record ORDER BY id")]
        released = [{"version": r["version"], "lines": json.loads(r["lines"]), "cents": r["cents"]} for r in
                    self.reader.execute('SELECT version, lines, cents FROM "release" ORDER BY id')]
        return {
            "version": latest["version"] if latest else 0, "choice": latest["choice"] if latest else None,
            "result": json.loads(latest["result"]) if latest else None, "record": record, "released": released,
        }
