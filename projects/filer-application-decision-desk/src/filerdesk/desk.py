"""Applications, runs and decisions. A decision is taken with the token of one run, and a run is
tied to one form and one version of the document."""

import json
import secrets
import threading
import time
from datetime import UTC, date, datetime
from pathlib import Path

from . import checks, samples
from .asl import Machine, StepError, Stopped
from .policy import Policies
from .services import Services, put_object
from .steps import FUNCTIONS
from .store import GENESIS, Store, append, canonical, digest, link, now

INFRA = Path(__file__).parents[2] / "infra"
MAX_ROOMS, MAX_APPLICATIONS, MAX_RUNS = 200, 30, 25
AFTER_DECISION = ("IssueAccess", "ReturnToFiler")
DONE = ("APPROVED", "RETURNED")
FAULTS = {"answer_lost": "IssueAccess", "storage_down": "ReadDocument", "overreach": "CheckApplication"}


class Problem(Exception):
    """Something the caller can act on. extra is added to the answer."""

    def __init__(self, status: int, message: str, **extra):
        super().__init__(message)
        self.status, self.extra = status, extra


def evidence_of(form: dict, version: int, sha256: str, submitted_on: str) -> str:
    return digest(canonical([form, version, sha256, submitted_on, checks.RULES_VERSION]))


def today() -> str:
    return datetime.now(UTC).date().isoformat()


class Desk:
    def __init__(self, path: Path):
        self.store = Store(path)
        self.machine = Machine(json.loads((INFRA / "state-machine.asl.json").read_text()))
        self.policies = Policies(INFRA / "template.yaml")
        self.filling = threading.RLock()

    # Rooms

    def enter(self, room: str):
        """A second request of a new room waits here until all samples are in it."""
        with self.filling:
            self._enter(room)

    def _enter(self, room: str):
        with self.store.write() as db:
            if db.execute("update rooms set last_seen = ? where id = ?", (time.time(), room)).rowcount:
                return
            db.execute("insert into rooms values (?, ?)", (room, time.time()))
            extra = "select id from rooms where id <> ? order by last_seen desc limit -1 offset ?"
            db.execute(f"delete from rooms where id in ({extra})", (room, MAX_ROOMS - 1))
        self._fill(room)

    def reset(self, room: str):
        with self.filling:
            with self.store.write() as db:
                db.execute("delete from rooms where id = ?", (room,))
            self.enter(room)

    def _fill(self, room: str):
        day = date.fromisoformat(today())
        for sample in samples.applications(day):
            number = self.submit(room, "filer", secrets.token_hex(8), sample["form"], sample["document"],
                                 sample["submitted_on"], sample.get("fault"))  # fmt: skip
            if sample.get("approve"):
                self.decide(room, "examiner-b", number, self._current(room, number)["token"], "APPROVE", "")

    # Submitting

    def submit(self, room, actor, key, form, text, submitted_on=None, fault=None) -> str:
        body = digest(canonical([form, text]))
        with self.store.write() as db:
            before = db.execute("select * from submissions where room = ? and key = ?", (room, key)).fetchone()
            if before:
                if before["body"] != body:
                    raise Problem(422, "This Idempotency-Key was already used for a different application.")
                sql = "select number from applications where id = ?"
                return db.execute(sql, (before["application"],)).fetchone()["number"]
            count = db.execute("select count(*) as n from applications where room = ?", (room,)).fetchone()["n"]
            if count >= MAX_APPLICATIONS:
                raise Problem(409, f"This demo keeps {MAX_APPLICATIONS} applications. Reset the sample data first.")
            number = f"FA-{1001 + count}"
            sql = "insert into applications (room, number, status) values (?, ?, 'CHECKING') returning id"
            app = db.execute(sql, (room, number)).fetchone()["id"]
            db.execute("insert into submissions values (?, ?, ?, ?)", (room, key, body, app))
            run = self._new_run(db, room, actor, app, number, form, text, submitted_on or today(), "SUBMITTED", fault)
        self._go(room, run)
        return number

    def replace(self, room, actor, number, form, text) -> str:
        with self.store.write() as db:
            app, run = self._load(db, room, number)
            if app["status"] == "APPROVED" or app["status"] == "DECIDING":
                raise Problem(409, f"{number} is already decided. A new document cannot change that.")
            if run["state"] == "FAILED" and run["step"] in AFTER_DECISION:
                raise Problem(409, f"{number} is decided, but the last step is held. Support has to finish it first.")
            new = self._new_run(db, room, actor, app["id"], number, form or json.loads(run["form"]), text, today(), "REPLACED")
        self._go(room, new)
        return number

    def _new_run(self, db, room, actor, app, number, form, text, submitted_on, action, fault=None) -> int:
        """text is None when the stored document is checked again."""
        count = db.execute("select count(*) as n from runs where application = ?", (app,)).fetchone()["n"]
        if count >= MAX_RUNS:
            raise Problem(409, f"This demo runs one application at most {MAX_RUNS} times. Reset the sample data.")
        key = f"documents/{number}.txt"
        if text is None:
            sql = "select version, sha256 from runs where application = ? order by id desc limit 1"
            version, sha = db.execute(sql, (app,)).fetchone()
        else:
            version, sha = put_object(db, room, key, text), digest(text)
        db.execute(
            "update runs set state = 'STOPPED', token = null where application = ? and state in ('RUNNING', 'WAITING')", (app,)
        )
        evidence = evidence_of(form, version, sha, submitted_on)
        sql = """insert into runs (application, version, form, sha256, submitted_on, evidence, state, step, fault)
                 values (?, ?, ?, ?, ?, ?, 'RUNNING', ?, ?) returning id"""
        args = (app, version, canonical(form), sha, submitted_on, evidence, self.machine.start, fault)
        run = db.execute(sql, args).fetchone()["id"]
        data = {"application": app, "run": run, "form": form, "submitted_on": submitted_on,
                "document": {"key": key, "version": version, "sha256": sha}}  # fmt: skip
        db.execute("update runs set data = ? where id = ?", (canonical(data), run))
        db.execute("update applications set run = ?, status = 'CHECKING' where id = ?", (run, app))
        append(db, room, actor, action, number, {"version": version, "evidence": evidence})
        return run

    # Running

    def _go(self, room: str, run: int, start: str | None = None):
        with self.store.read() as db:
            row = db.execute(
                "select r.*, a.number from runs r join applications a on a.id = r.application where r.id = ?", (run,)
            ).fetchone()
        data = json.loads(row["data"])

        def checkpoint(step, data):
            with self.store.write() as db:
                sql = "update runs set step = ?, data = ? where id = ? and state = 'RUNNING'"
                if not db.execute(sql, (step, canonical(data), run)).rowcount:
                    raise Stopped()

        def record(step, attempt, error, wait):
            with self.store.write() as db:
                sql = "insert into attempts (run, step, attempt, error, detail, wait, at) values (?, ?, ?, ?, ?, ?, ?)"
                db.execute(sql, (run, step, attempt, error and error.name, str(error or ""), wait, now()))

        def invoke(function, step, data, attempt):
            with self.store.read() as db:
                fault = db.execute("select fault from runs where id = ?", (run,)).fetchone()["fault"]
            hit = fault if fault and FAULTS[fault] == step else None
            if hit == "storage_down":
                raise StepError("S3.SlowDown", "The bucket did not answer.")
            event = json.loads(canonical(data))
            if hit == "overreach":
                event["cleanup"] = True
            if function == "OpenDecision":
                event = {"token": self._token(run), "input": event}
            aws = Services(self.store, self.policies, function, room)
            result = FUNCTIONS[self.policies.handlers[function]](event, aws)
            if hit == "answer_lost":
                self._clear_fault(run)
                raise StepError("States.Timeout", "The step saved its work, but its answer never arrived.")
            return result

        try:
            end = self.machine.run(data, start or row["step"], invoke, checkpoint, record)
        except Stopped:
            return
        with self.store.write() as db:
            sql = "update runs set state = ?, step = ?, data = ?, fault = null where id = ? and state = 'RUNNING'"
            if not db.execute(sql, (end.how, end.failed_at or end.state, canonical(data), run)).rowcount:
                return
            if end.how == "WAITING":
                return
            status = {"Approved": "APPROVED", "Returned": "RETURNED"}.get(end.state, "HELD")
            db.execute("update applications set status = ? where id = ? and run = ?", (status, row["application"], run))
            detail = {"evidence": row["evidence"]}
            if status == "APPROVED":
                detail["access"] = data["access"]["number"]
            if status == "HELD":
                detail |= {"step": end.failed_at, "error": data["failure"]["Error"]}
            append(db, room, "pipeline", status, row["number"], detail)

    def _token(self, run: int) -> str:
        with self.store.write() as db:
            db.execute("update runs set token = ? where id = ? and token is null", (secrets.token_urlsafe(24), run))
            return db.execute("select token from runs where id = ?", (run,)).fetchone()["token"]

    def _clear_fault(self, run: int):
        with self.store.write() as db:
            db.execute("update runs set fault = null where id = ?", (run,))

    # Deciding

    def decide(self, room, actor, number, token, choice, note) -> str:
        note = note.strip()
        with self.store.write() as db:
            app, run = self._load(db, room, number)
            if run["state"] != "WAITING" or run["token"] != token:
                raise self._too_late(db, app, run, token)
            data = json.loads(run["data"])
            results = data["checks"]["results"]
            failed = [c["title"] for c in results if c["result"] == checks.FAIL]
            open_points = [c["title"] for c in results if c["result"] == checks.REVIEW]
            first = db.execute("select * from decisions where run = ?", (run["id"],)).fetchone()
            if choice == "APPROVE" and failed:
                raise Problem(422, f"Not approved. These checks fail: {', '.join(failed)}.")
            if choice == "APPROVE" and first and first["examiner"] == actor:
                raise Problem(403, "You gave the first approval. A second examiner has to give the other one.")
            if choice == "APPROVE" and open_points and not first and len(note) < 10:
                raise Problem(422, f"Write down why this is fine: {', '.join(open_points)}.")
            if choice == "APPROVE":
                # The check ran earlier; another application of this filer may have been approved since.
                sql = """select a.number from applications a join runs r on r.id = a.run
                         join decisions d on d.run = r.id and d.outcome = 'APPROVE'
                         where a.room = ? and a.id <> ? and a.status in ('DECIDING', 'APPROVED', 'HELD')
                         and json_extract(r.form, '$.tax_number') = ?"""
                other = db.execute(sql, (room, app["id"], json.loads(run["form"])["tax_number"])).fetchone()
                if other:
                    raise Problem(422, f"Not approved. {other['number']} was approved for this tax number in the meantime.")
            if choice == "RETURN" and not failed and len(note) < 10:
                raise Problem(422, "No check fails, so write down for the filer why this comes back.")
            detail = {"choice": choice, "version": run["version"], "evidence": run["evidence"], "note": note}
            db.execute(
                "insert into decisions (run, examiner, outcome, note, at) values (?, ?, ?, ?, ?)"
                " on conflict (run, examiner) do update set outcome = excluded.outcome, note = excluded.note, at = excluded.at",
                (run["id"], actor, choice, note, now()),
            )
            append(db, room, actor, "DECIDED", number, detail)
            if choice == "APPROVE" and open_points and not first:
                db.execute("update applications set status = 'SECOND' where id = ?", (app["id"],))
                return number
            answer = {"outcome": choice, "note": note, "by": actor}
            step = self.machine.answer(data, run["step"], answer)
            db.execute(
                "update runs set state = 'RUNNING', token = null, step = ?, data = ? where id = ?",
                (step, canonical(data), run["id"]),
            )
            db.execute("update applications set status = 'DECIDING' where id = ?", (app["id"],))
        self._go(room, run["id"])
        return number

    def _too_late(self, db, app, run, token) -> Problem:
        if app["status"] in (*DONE, "DECIDING"):
            sql = "select examiner, outcome from decisions where run = ? order by id desc limit 1"
            last = db.execute(sql, (run["id"],)).fetchone()
            verb = "approved" if last["outcome"] == "APPROVE" else "returned"
            return Problem(
                409, f"{app['number']} was already {verb} by {samples.PEOPLE[last['examiner']]}. Your decision was not recorded."
            )
        if run["state"] == "FAILED":
            return Problem(409, f"Nothing was decided. {app['number']} is held for support.")
        return Problem(
            409,
            f"Nothing was decided. What you had open is out of date: {app['number']} now stands on document"
            f" version {run['version']}, and that has to be read first.",
            version=run["version"],
        )

    def redrive(self, room, actor, number) -> str:
        """Goes on from the step that failed. What earlier steps finished is kept."""
        with self.store.write() as db:
            app, run = self._load(db, room, number)
            if run["state"] != "FAILED":
                raise Problem(409, f"{number} is not held, so there is nothing to run again.")
            data = json.loads(run["data"])
            data.pop("failure", None)
            db.execute("update runs set state = 'RUNNING', data = ? where id = ?", (canonical(data), run["id"]))
            decided = run["step"] in AFTER_DECISION
            db.execute("update applications set status = ? where id = ?", ("DECIDING" if decided else "CHECKING", app["id"]))
            append(db, room, actor, "RUN_AGAIN", number, {"step": run["step"], "evidence": run["evidence"]})
        self._go(room, run["id"])
        return number

    # Breaking it on purpose

    def break_it(self, room, number, kind) -> str:
        if kind == "replace":
            with self.store.read() as db:
                _, run = self._load(db, room, number)
                text = self._document(db, room, number, run["version"])
            return self.replace(room, "filer", number, None, samples.spoil(text, date.fromisoformat(today())))
        with self.store.write() as db:
            app, run = self._load(db, room, number)
            if run["state"] != "WAITING":
                raise Problem(409, f"{number} is not waiting for a decision, so this cannot be tried on it.")
            if kind == "answer_lost":
                db.execute("update runs set fault = ? where id = ?", (kind, run["id"]))
                return number
            args = (app["id"], number, json.loads(run["form"]), None, run["submitted_on"], "CHECKED_AGAIN", kind)
            new = self._new_run(db, room, "support", *args)
        self._go(room, new)
        return number

    def tamper(self, room, what) -> str:
        """Does what somebody with full rights on the database could do."""
        with self.store.write() as db:
            sql = "select * from audit where room = ? and action = 'DECIDED' order by seq limit 1"
            row = db.execute(sql, (room,)).fetchone()
            if what == "document":
                key, version = f"documents/{row['application']}.txt", json.loads(row["detail"])["version"]
                sql = "select body from objects where room = ? and key = ? and version = ?"
                body = db.execute(sql, (room, key, version)).fetchone()["body"]
                sql = "update objects set body = ? where room = ? and key = ? and version = ?"
                db.execute(sql, (body.replace("Managing", "Acting", 1) + " ", room, key, version))
                return f"Document version {version} of {row['application']} was rewritten in the bucket."
            trigger = db.execute("select sql from sqlite_master where name = 'audit_no_update'").fetchone()["sql"]
            db.execute("drop trigger audit_no_update")
            args = (row["detail"].replace("APPROVE", "RETURN"), room, row["seq"])
            db.execute("update audit set detail = ? where room = ? and seq = ?", args)
            db.execute(trigger)
            return f"Audit row {row['seq']} now says that {row['application']} was returned."

    # Reading

    def verify(self, room) -> dict:
        """Recomputes the chain, and for each decision the evidence it was taken on."""
        problems = []
        with self.store.read() as db:
            rows = db.execute("select * from audit where room = ? order by seq", (room,)).fetchall()
            prev = GENESIS
            for i, r in enumerate(rows, 1):
                good = link(prev, i, r["at"], r["actor"], r["action"], r["application"], r["detail"])
                if r["seq"] != i or r["prev"] != prev or r["hash"] != good:
                    problems.append(
                        {"seq": r["seq"], "text": f"Row {r['seq']} was changed after it was written, or a row before it is gone."}
                    )
                    break
                prev = r["hash"]
            decided = [r for r in rows if r["action"] == "DECIDED"]
            for r in decided:
                detail = json.loads(r["detail"])
                sql = """select r.* from runs r join applications a on a.id = r.application
                         where a.room = ? and a.number = ? and r.evidence = ? order by r.id desc limit 1"""
                run = db.execute(sql, (room, r["application"], detail["evidence"])).fetchone()
                again = None
                if run:
                    sha = digest(self._document(db, room, r["application"], run["version"]))
                    again = evidence_of(json.loads(run["form"]), run["version"], sha, run["submitted_on"])
                if again != detail["evidence"]:
                    problems.append(
                        {
                            "seq": r["seq"],
                            "text": f"The document or form behind the decision on {r['application']} is not the one decided on.",
                        }
                    )
        return {"rows": len(rows), "decisions": len(decided), "problems": problems}

    @staticmethod
    def _document(db, room, number, version) -> str:
        sql = "select body from objects where room = ? and key = ? and version = ?"
        return db.execute(sql, (room, f"documents/{number}.txt", version)).fetchone()["body"]

    def version(self, room, number) -> int:
        return self._current(room, number)["version"]

    def _current(self, room, number):
        with self.store.read() as db:
            return self._load(db, room, number)[1]

    @staticmethod
    def _load(db, room, number):
        app = db.execute("select * from applications where room = ? and number = ?", (room, number)).fetchone()
        if app is None:
            raise Problem(404, f"There is no application {number[:20]}.")
        return app, db.execute("select * from runs where id = ?", (app["run"],)).fetchone()

    def queue(self, room) -> list[dict]:
        with self.store.read() as db:
            rows = db.execute(
                "select a.number, a.status, r.version, r.form, r.submitted_on from applications a"
                " join runs r on r.id = a.run where a.room = ? order by a.id",
                (room,),
            ).fetchall()
        return [
            {"number": r["number"], "status": r["status"], "version": r["version"],
             "entity": json.loads(r["form"])["entity"], "submitted_on": r["submitted_on"]}
            for r in rows
        ]  # fmt: skip

    def detail(self, room, number, with_token: bool) -> dict:
        with self.store.read() as db:
            app, run = self._load(db, room, number)
            data = json.loads(run["data"])
            attempts = db.execute(
                "select r.version, r.id as run, t.step, t.attempt, t.error, t.detail, t.wait, t.at from attempts t"
                " join runs r on r.id = t.run where r.application = ? order by t.id",
                (app["id"],),
            ).fetchall()
            decisions = db.execute(
                "select examiner, outcome, note, at from decisions where run = ? order by id", (run["id"],)
            ).fetchall()
            access = db.execute("select number from access_numbers where application = ?", (app["id"],)).fetchall()
            letter = db.execute("select body from letters where run = ?", (run["id"],)).fetchone()
            sql = "select seq, at, actor, action, detail, hash from audit where room = ? and application = ? order by seq"
            trail = db.execute(sql, (room, number)).fetchall()
            text = self._document(db, room, number, run["version"])
        failure = data.get("failure")
        return {
            "number": number,
            "status": app["status"],
            "version": run["version"],
            "form": json.loads(run["form"]),
            "document": text,
            "submitted_on": run["submitted_on"],
            "evidence": run["evidence"],
            "checks": data.get("checks", {}).get("results", []),
            "run": run["id"],
            "armed": run["fault"],
            "failure": failure and {"step": failure["State"], "error": failure["Error"], "cause": failure["Cause"]},
            "token": run["token"] if with_token else None,
            "attempts": [dict(a) for a in attempts],
            "decisions": [dict(d) for d in decisions],
            "access_numbers": [a["number"] for a in access],
            "letter": letter and letter["body"],
            "trail": [{**dict(t), "detail": json.loads(t["detail"])} for t in trail],
        }
