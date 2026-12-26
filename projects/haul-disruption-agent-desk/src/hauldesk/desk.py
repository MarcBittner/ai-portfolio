"""What a visitor can do: write in the log, run the agent, answer a line, approve a plan."""

import json
import logging
import re
import secrets
from concurrent.futures import ThreadPoolExecutor

from .agent import FAULTS, Agent, Stopped, conclude
from .planning import judge, situation, without_ramp_b
from .reading import Fact, settle
from .site import clock
from .store import Store

log = logging.getLogger(__name__)
MAX_LINES = 40
MAX_RUNS = 60
ROLES = {"dispatcher": 1, "supervisor": 2}


class Refused(Exception):
    """The message is shown to the reader."""

    def __init__(self, message: str, code: int = 409):
        super().__init__(message)
        self.code = code


class Desk:
    def __init__(self, store: Store | None = None):
        self.store = store or Store()
        self.pool = ThreadPoolExecutor(4)

    def open(self) -> str:
        visit = secrets.token_urlsafe(12)
        self.store.open_visit(visit)
        return visit

    def know(self, visit: str) -> None:
        if not self.store.touch(visit):
            raise Refused("This page's data is gone. Reset the sample data.", 404)

    def add_line(self, visit: str, text: str) -> None:
        text = " ".join(re.sub(r"[\x00-\x1f]", " ", text).split())
        if not text:
            raise Refused("Write something first.", 422)
        with self.store.change() as db:
            count = db.execute("SELECT COUNT(*) FROM line WHERE visit = ?", (visit,)).fetchone()[0]
            if count >= MAX_LINES:
                raise Refused(f"The log is full at {MAX_LINES} lines. Reset the sample data.")
            db.execute("UPDATE visit SET now = now + 2 WHERE id = ?", (visit,))
            now = db.execute("SELECT now FROM visit WHERE id = ?", (visit,)).fetchone()[0]
            db.execute("INSERT INTO line VALUES (?, ?, ?, ?)", (visit, count + 1, clock(now), text))

    def start(self, visit: str, fault: str) -> int:
        if fault not in FAULTS:
            raise Refused("There is no such test.", 422)
        with self.store.change() as db:
            if db.execute("SELECT 1 FROM run WHERE visit = ? AND status = 'running'", (visit,)).fetchone():
                raise Refused("The agent is still running.")
            if db.execute("SELECT COUNT(*) FROM run WHERE visit = ?", (visit,)).fetchone()[0] >= MAX_RUNS:
                raise Refused(f"{MAX_RUNS} runs are the limit. Reset the sample data.")
            run = db.execute(
                """INSERT INTO run (visit, status, fault, lines, now)
                   SELECT id, 'running', ?, (SELECT COUNT(*) FROM line WHERE visit = visit.id), now FROM visit WHERE id = ?""",
                (fault, visit)).lastrowid
        self.pool.submit(self.drive, run)
        return run

    def resume(self, visit: str, run: int) -> None:
        with self.store.change() as db:
            if not db.execute("UPDATE run SET status = 'running', error = NULL WHERE id = ? AND visit = ? AND status = 'stopped'",
                              (run, visit)).rowcount:
                raise Refused("This run is not stopped.")
        self.pool.submit(self.drive, run)

    def drive(self, run: int) -> None:
        try:
            result = Agent(self.store, run).work()
            self.end(run, "done", None, result)
        except Stopped:
            self.end(run, "stopped", "The agent's process is gone. Its journal is still there.", None)
        except Exception:
            log.exception("run failed")
            self.end(run, "failed", "The run failed on our side. Start a new one.", None)

    def end(self, run: int, status: str, error: str | None, result: dict | None) -> None:
        with self.store.change() as db:
            db.execute("UPDATE run SET status = ?, error = ?, result = ? WHERE id = ?",
                       (status, error, json.dumps(result) if result else None, run))

    def _finished(self, visit: str, run: int):
        row = self.store.one("SELECT * FROM run WHERE id = ? AND visit = ?", run, visit)
        if row is None or row["status"] != "done":
            raise Refused("There is no finished run with this number.", 404)
        if self.store.one("SELECT MAX(id) AS last FROM run WHERE visit = ?", visit)["last"] != run:
            raise Refused("There is a newer run. Use that one.")
        return row

    def answer(self, visit: str, run: int, line: int, value: str) -> None:
        self._finished(visit, run)
        if self.store.one("SELECT 1 FROM sent WHERE run = ?", run):
            raise Refused("This plan is approved already. Run the agent again.")
        if line not in self.store.lines(visit):
            raise Refused("There is no such log line.", 422)
        with self.store.change() as db:
            db.execute("INSERT OR REPLACE INTO answer VALUES (?, ?, ?)", (visit, line, value))
        self.end(run, "done", None, conclude(self.store, run))

    def approve(self, visit: str, run: int, role: str) -> None:
        with self.store.lock:
            row = self._finished(visit, run)
            if self.store.one("SELECT 1 FROM sent WHERE run = ?", run):
                return  # a second press changes nothing
            result = json.loads(row["result"])
            plan = result["plan"]
            newer = [n for n in self.store.lines(visit).values() if n.number > row["lines"]]
            if newer:
                raise Refused(f"The log has a new line since this plan was made: \"{newer[-1].text}\" Run the agent again.")
            if plan is None:
                raise Refused("There is no plan to approve.")
            if result["open_lines"]:
                raise Refused("A log line is still open. Say first whether it takes anything out of work.")
            if ROLES[role] < ROLES[plan["needs"]]:
                rule = result["rules"]["dispatcher_moves"]
                raise Refused(f"{len(plan['moves'])} trucks change place. A dispatcher may move up to {rule['value']} "
                              f"({rule['doc']} revision {rule['revision']}). The shift supervisor has to approve.", 403)
            faults = self.check_again(visit, run, plan)
            if faults:
                raise Refused(f"The plan no longer passes: {faults[0]} Run the agent again.")
            with self.store.change() as db:
                db.execute("INSERT INTO sent VALUES (?, ?, ?, ?, ?)", (run, visit, clock(self.store.now(visit)), role, json.dumps(plan["moves"])))
                db.executemany("UPDATE position SET unit = ? WHERE visit = ? AND truck = ?",
                               [(m["to"], visit, m["truck"]) for m in plan["moves"]])

    def check_again(self, visit: str, run: int, plan: dict) -> list[str]:
        """The stored plan is judged once more against facts read from the journal, not against its stored verdict."""
        found = {s["key"]: s["output"] for s in self.store.steps(run)}
        state, _ = settle([Fact(**f) for f in found["facts"]["facts"]], self.store.lines(visit), self.store.answers(visit))
        rules = {key: rule["value"] for key, rule in found["procedures"].items()}
        s, _ = situation(self.store.now(visit), state, found["blast_schedule"], rules, self.store.positions(visit))
        return judge(without_ramp_b(s) if plan["by_choice"] else s, plan["assign"])["faults"]

    def view(self, visit: str) -> dict:
        row = self.store.one("SELECT * FROM run WHERE visit = ? ORDER BY id DESC LIMIT 1", visit)
        run = None
        if row:
            steps = [{k: s[k] for k in ("number", "key", "state", "title", "note", "ms", "attempt")} for s in self.store.steps(row["id"])]
            sent = self.store.one("SELECT * FROM sent WHERE run = ?", row["id"])
            run = {"id": row["id"], "status": row["status"], "fault": row["fault"], "error": row["error"], "steps": steps, "lines": row["lines"],
                   "result": json.loads(row["result"]) if row["result"] else None,
                   "sent": {"at": sent["at"], "role": sent["role"], "moves": json.loads(sent["moves"])} if sent else None}
        lines = self.store.lines(visit)
        return {"visit": visit, "now": clock(self.store.now(visit)), "positions": self.store.positions(visit),
                "lines": [{"number": n.number, "at": n.at, "text": n.text} for n in lines.values()], "run": run}
