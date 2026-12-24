"""Plays the night again from its list of actions. Nothing is kept between two requests."""
import shutil
import sqlite3
import tempfile
from pathlib import Path

from .checks import START_APP, STEPS, check, clock, created, way_back, window
from .logs import read_log, redact
from .samples import DUPLICATE, DUPLICATE_ROWS, build
from .sql import Batch, Database, SqlError, batches, content, shape, translate

TEAMS = ("DBA", "Dev Support", "Networking", "EA")
KEYS = [k for k, *_ in STEPS]
MINUTES = {k: m for k, _, m in STEPS}
TITLES = {k: t for k, t, _ in STEPS}
FIX = Batch(1, "", translate(f"UPDATE [dbo].[Loan] SET [LoanNumber] = N'{DUPLICATE}-T' WHERE [LoanId] = {DUPLICATE_ROWS[1]};"))


class NotAllowed(Exception):
    pass


def hhmm(minute: int) -> str:
    return f"{minute // 60 % 24:02}:{minute % 60:02}"


class Night:
    def __init__(self, n: dict, folder: Path):
        self.n, self.t = n, n["ticket"]
        self.live, self.start_copy, self.backup = folder / "live.db", folder / "start.db", folder / "backup.db"
        build(self.live, n["trouble"] == "duplicates")
        shutil.copyfile(self.live, self.start_copy)
        self.first = shape(self.live)
        self.db = Database(self.live)
        self.now, self.end = window(self.t)
        self.began = self.now
        self.at = 0
        self.status, self.result = "ready", ""
        self.failure: dict | None = None
        self.answer: dict | None = None
        self.tries, self.runs = 0, {}
        self.log: list[dict] = []
        self.scripts = {"runonce": batches(n["runonce"]), "script": batches(n["script"])}
        self.ran = {"runonce": 0, "script": 0}
        self.checks_after: list[dict] = []
        self.share_open = n["trouble"] != "share"

    # what happened

    def note(self, text: str, kind: str = "step"):
        self.log.append({"time": hhmm(self.now), "text": redact(text)[0], "kind": kind})

    @property
    def step(self) -> str:
        return KEYS[min(self.at, len(KEYS) - 1)]

    def changed(self) -> bool:
        """A batch that failed half way counts too, so the data decides and not the number of batches."""
        return any(self.ran.values()) or content(self.live) != content(self.start_copy)

    def turn_back(self) -> int:
        return self.end - way_back(self.n)

    # steps

    def one(self, resume: bool = False):
        key = self.step
        self.now += MINUTES[key]
        self.runs[key] = self.runs.get(key, 0) + 1
        try:
            text = getattr(self, f"do_{key}")(resume)
        except SqlError as e:
            self.status, self.answer = "failed", None
            self.failure = {"step": key, "log": redact(str(e))[0], "time": hhmm(self.now)}
            self.note(f"{TITLES[key]}: failed. {e}", "bad")
            return
        self.failure = self.answer = None
        self.note(f"{TITLES[key]}: done. {text}")
        self.at += 1
        self.status = "paused"
        if self.at == len(KEYS):
            self.status, self.result = "done", "deployed"

    def do_tell(self, _):
        return f"Start posted in {self.t['number']} and on the bridge (stand-in)."

    def do_stop(self, _):
        return "No user is connected and the queue is empty (stand-in)."

    def do_backup(self, _):
        shutil.copyfile(self.live, self.backup)
        if content(self.backup) != content(self.live):
            raise SqlError("Check failed: the backup differs from the database.")
        s = shape(self.backup)
        return f"The copy was read back and matches: {sum(s['rows'].values())} rows in {len(s['rows'])} tables."

    def play(self, key: str, first: int):
        todo = self.scripts[key]
        blocker = None
        if key == "runonce" and self.n["trouble"] == "lock" and self.runs[key] == 1:
            blocker = Database(self.live)
            blocker.db.execute("BEGIN")
            blocker.db.execute("UPDATE dbo.RateLock SET Status = Status WHERE RateLockId = 1")
        try:
            for i in range(first, len(todo)):
                self.db.run(todo[i])
                self.ran[key] = max(self.ran[key], i + 1)
        finally:
            if blocker:
                blocker.db.execute("ROLLBACK")
                blocker.close()
        return f"{len(todo) - first} of {len(todo)} batches run."

    def do_runonce(self, resume):
        return self.play("runonce", self.ran["runonce"] if resume else 0)

    def do_script(self, resume):
        return self.play("script", self.ran["script"] if resume else 0)

    def do_web(self, _):
        return "2 of 2 pods are ready with the tenant's variables (stand-in)."

    def do_admin(self, _):
        if not self.share_open:
            raise SqlError("Copy-Item : The network path was not found.\n"
                           "    + CategoryInfo : NotSpecified: (\\\\ctx-02\\AdminTool$:String) [Copy-Item], IOException\n"
                           "ctx-01 copied. ctx-02 not reached.")
        return "ctx-01 and ctx-02 have the new package (stand-in)."

    def do_validate(self, _):
        before, now = shape(self.backup), shape(self.live)
        out = self.checks_after = []

        def test(ok, good, bad):
            out.append({"ok": bool(ok), "text": good if ok else bad})
        test(now["version"] == self.t["release"], f"The database reports release {self.t['release']}",
             f"The database reports release {now['version'] or 'none'}, not {self.t['release']}")
        for table, count in before["rows"].items():
            left = now["rows"].get(table, 0)
            if left < count and not (table not in now["rows"] and f"[dbo].[{table}]" in self.n["signoffs"]):
                test(False, "", f"{table} has {left} rows, the backup has {count}")
        if not any(not c["ok"] and "backup has" in c["text"] for c in out):
            test(True, "No table that stays has fewer rows than in the backup", "")
        for name in sorted(created(self.n["report"])):
            test(name in now["indexes"] or name in now["rows"], f"{name} exists", f"{name} is missing")
        test(self.smoke(), "A test rate lock was saved and taken back", "A test rate lock could not be saved")
        bad = [c["text"] for c in out if not c["ok"]]
        if bad:
            raise SqlError("\n".join(f"Check failed: {b}" for b in bad))
        return f"{len(out)} of {len(out)} checks passed."

    def smoke(self) -> bool:
        db = self.db.db
        db.execute("SAVEPOINT smoke")
        try:
            db.execute("INSERT INTO dbo.RateLock (RateLockId, LoanId, ExpiresOn, Status) "
                       "VALUES (999999, 1, '2026-08-01', 'Active')")
            return True
        except sqlite3.Error:
            return False
        finally:
            db.execute("ROLLBACK TO smoke")
            db.execute("RELEASE smoke")

    def do_handover(self, _):
        return "The customer confirmed the hand-over (stand-in). Log and script output are attached to the ticket."

    # decisions

    def act(self, a: dict):
        do = a["do"]
        if self.status == "done":
            raise NotAllowed("The night is over. Start it again to try something else.")
        if do in ("run", "step"):
            if self.status == "failed":
                raise NotAllowed("A step failed. Decide what to do with it first.")
            if self.status == "ready":
                checks = check(self.n)
                n = sum(c["level"] == "block" for c in checks)
                if n:
                    raise NotAllowed(f"{n} {'check still blocks' if n == 1 else 'checks still block'} the start.")
                self.note(f"Compared before the start: ticket, variables, report and scripts. {len(checks)} checks, none blocks.")
                for c in checks:
                    if c["title"].startswith("Data loss"):
                        self.note(f"{c['title']}: {c['text']}")
            self.go_on(do == "run")
        elif do in ("again", "resume", "escalate"):
            if self.status != "failed":
                raise NotAllowed("No step has failed.")
            if do == "escalate":
                return self.escalate(a.get("team"))
            fixed = self.failure["step"] in self.ran and self.answer and self.answer["solved"]
            if do == "resume" and not fixed:
                raise NotAllowed("Go on from the failed batch only after its cause is gone.")
            self.note(f"{TITLES[self.step]}: {'going on from the failed batch' if do == 'resume' else 'running it again'}.")
            self.one(resume=do == "resume")
            if self.status == "paused":
                self.go_on(True)
        elif do == "restore":
            if self.status == "ready":
                raise NotAllowed("Nothing has started, so there is nothing to undo.")
            self.go_back()

    def go_on(self, everything: bool):
        self.one()
        while everything and self.status == "paused":
            self.one()

    def owner(self) -> str:
        """The team for this failure. A retry that failed again also needs somebody."""
        return read_log(self.failure["log"])["team"] or "DBA"

    def escalate(self, team):
        if team not in TEAMS:
            raise NotAllowed("Pick a team.")
        self.note(f"Escalated to {team}.")
        self.now += self.n["times"][team]
        right = self.owner()
        solved, text = False, f"This is not ours. From the log it looks like {right}."
        if team == right:
            text = "We cannot solve this tonight. It needs a new release. Roll back."
            if self.failure["step"] == "admin" and not self.share_open:
                self.share_open = solved = True
                text = "A firewall rule for ctx-02 was missing. It is open now. Run the step again."
            elif self.failure["step"] == "runonce" and "Msg 1222" in self.failure["log"]:
                solved = True
                text = "A report held the lock. It has finished. Run the step again."
            elif self.n["trouble"] == "duplicates" and self.failure["step"] == "script" and self.has_duplicate():
                self.db.run(FIX)
                solved = True
                text = (f"Loan {DUPLICATE_ROWS[1]} is a training loan that was typed with the number of a real one. "
                        f"We renamed it to {DUPLICATE}-T. Go on from the failed batch, do not start the script over.")
        self.answer = {"team": team, "solved": solved, "text": text}
        self.note(f"{team} answered (stand-in): {text}", "answer")

    def has_duplicate(self) -> bool:
        try:
            return self.db.db.execute("SELECT COUNT(*) FROM dbo.Loan WHERE LoanNumber = ?", (DUPLICATE,)).fetchone()[0] > 1
        except sqlite3.Error:
            return False

    def go_back(self):
        if self.changed():
            self.now += self.n["times"]["restore"]
            self.db.detach()
            shutil.copyfile(self.backup, self.live)
            self.db.attach()
            self.ran = {"runonce": 0, "script": 0}
            self.now += self.n["times"]["recheck"] + START_APP
            same = content(self.live) == content(self.start_copy)
            self.note("Backup restored and compared: " + ("the database is as it was at the start." if same else
                                                          "it differs from the start. Call the DBA."), "step" if same else "bad")
            self.note("The old web containers and admin tool are in place and started (stand-in).")
        else:
            self.now += START_APP
            self.note("Nothing in the database had changed. The old version was started again.")
        self.now += MINUTES["handover"]
        self.note(f"Told the customer: release {self.t['release']} is not installed, the old version runs.")
        self.status, self.result = "done", "rolled back"

    # what to do now

    def back_minutes(self) -> int:
        return way_back(self.n) if self.changed() else START_APP + MINUTES["handover"]

    def left(self) -> int:
        return sum(MINUTES[k] for k in KEYS[self.at:])

    def advice(self) -> dict | None:
        if self.status != "failed":
            return None
        log, last = read_log(self.failure["log"]), self.turn_back()
        back = f"Rolling back takes {self.back_minutes()} minutes."
        if self.answer and self.answer["solved"]:
            do = "resume" if self.ran.get(self.failure["step"]) else "again"
            done = self.now + self.left()
            if done <= self.end:
                why = f"The cause is gone. The rest takes {self.left()} minutes and ends at {hhmm(done)}, inside the window."
                if done - MINUTES["handover"] > last:
                    why += (f" But the last checks end at {hhmm(done - MINUTES['handover'])}. After {hhmm(last)} there is no time "
                            "left to roll back inside the window. Get the change manager's yes before you go on.")
                return {"do": do, "team": "", "why": why}
            return {"do": "restore", "team": "", "why": f"The cause is gone, but the rest would end at {hhmm(done)}, after the "
                    f"window. {back}"}
        if log["again"] and self.runs[self.failure["step"]] < 2 and not self.changed():
            return {"do": "again", "team": "", "why": "The other session was in the way and nothing was changed. "
                    "One more try is yours to make. If it fails again, escalate."}
        team = self.owner()
        reply = self.now + self.n["times"][team]
        if self.answer and self.answer["team"] == team:
            why = f"{team} cannot solve it tonight."
        elif reply <= last and reply + self.left() > self.end:
            why = (f"{team} would answer at {hhmm(reply)}. The rest takes {self.left()} minutes and would end after the "
                   "window.")
        elif reply <= last:
            return {"do": "escalate", "team": team, "why": f"{team} should answer by {hhmm(reply)}. "
                    + ("That is also the last minute to roll back." if reply == last else
                       f"You have to roll back at {hhmm(last)} at the latest, so there is time to ask.")}
        else:
            why = f"{team} would answer at {hhmm(reply)}. The last time to roll back is {hhmm(last)}."
        end = self.now + self.back_minutes()
        if end > self.end:
            why += f" Rolling back now already ends at {hhmm(end)}, after the window. Tell the customer now."
        return {"do": "restore", "team": "", "why": f"{why} {back}"}

    def options(self) -> list[dict]:
        if self.status != "failed":
            return []
        key = self.failure["step"]
        out = [{"do": "again", "label": "Run the step again", "ready": hhmm(self.now + MINUTES[key]),
                "note": ("Starts the script at batch 1 again" + (f", although {self.ran[key]} have run." if self.ran[key] else "."))
                if key in self.ran else "Repeats the whole step."}]
        if self.answer and self.answer["solved"] and self.ran.get(key):
            out.insert(0, {"do": "resume", "label": f"Go on from batch {self.ran[key] + 1}",
                           "ready": hhmm(self.now + MINUTES[key]), "note": "Leaves out the batches that are done."})
        back = "Restores the backup, compares it and starts the old version." if self.changed() else "Nothing was changed. Starts the old version again."
        out.append({"do": "restore", "label": "Roll back", "ready": hhmm(self.now + self.back_minutes()),
                    "note": back})
        return out

    def message(self) -> str:
        key, a = self.failure["step"], read_log(self.failure["log"])
        done = f"Batches done: {self.ran[key]} of {len(self.scripts[key])}. " if key in self.ran else ""
        text = (f"{self.t['number']}, {self.t['customer']}, {self.t['environment']}, database {self.t['database']}\n"
                f"Step {KEYS.index(key) + 1} of {len(KEYS)} failed at {self.failure['time']}: {TITLES[key]}\n\n"
                f"{self.failure['log']}\n\n{a['means']}\n{done}Tries: {self.runs[key]}. "
                f"The database {'has changed since the backup' if self.changed() else 'has not changed'}.\n"
                f"The application is stopped. We roll back at {hhmm(self.turn_back())} at the latest.\n"
                "What we need from you: the cause, and whether we can go on tonight.")
        return redact(text)[0]

    def customer_text(self) -> str:
        n, r = self.t["number"], self.t["release"]
        if self.result == "deployed":
            return f"{n}: release {r} is installed and checked. The application is open again since {hhmm(self.now)}."
        if self.result:
            return (f"{n}: release {r} is not installed. We went back to the previous version, which is open since "
                    f"{hhmm(self.now)}. We will propose a new date.")
        if self.status == "failed":
            return (f"{n}: we found a problem while {'changing the database' if self.failure['step'] in self.ran else 'installing'}"
                    f" and are working on it. The application stays closed. We decide by {hhmm(self.turn_back())} whether we "
                    "finish tonight or go back.")
        return f"{n}: the work on release {r} is going to plan. {self.at} of {len(KEYS)} steps are done."

    def database(self) -> dict:
        now, was = shape(self.live), self.first
        cols = lambda s: {f"{t}.{c}" for t, cs in s["columns"].items() if t in was["rows"] and t in s["rows"] for c in cs}
        return {"columns_added": sorted(x.split(".")[1] for x in cols(now) - cols(was)),
                "columns_gone": sorted(x.split(".")[1] for x in cols(was) - cols(now) if x.split(".")[0] in now["rows"]),
                "tables_added": sorted(set(now["rows"]) - set(was["rows"])),
                "tables_gone": sorted(set(was["rows"]) - set(now["rows"])),
                "indexes": now["indexes"], "version": now["version"], "version_before": was["version"],
                "runonce": now["runonce"], "changed": content(self.live) != content(self.start_copy),
                "same_as_backup": self.backup.exists() and content(self.live) == content(self.backup)}

    def view(self) -> dict:
        states = []
        for i, (k, title, m) in enumerate(STEPS):
            state = "done" if i < self.at else "failed" if self.failure and i == self.at else "next" if i == self.at else "open"
            if self.result == "rolled back" and i >= self.at:
                state = "not done"
            states.append({"key": k, "title": title, "minutes": m, "state": state})
        done = self.ran["script"]
        failed = self.failure and self.failure["step"] == "script"
        fail = None
        if self.failure:
            fail = {**self.failure, **read_log(self.failure["log"]), "message": self.message(), "tries": self.runs[self.step]}
        head = f"{self.t['number']} {self.t['customer']} {self.t['environment']} release {self.t['release']}"
        ticket = "\n".join([head, *(f"{e['time']}  {e['text']}" for e in self.log)])
        return {
            "status": self.status, "result": self.result, "step": self.step, "steps": states, "now": hhmm(self.now),
            "minute": self.now - self.began, "window": self.end - self.began, "turn_back": hhmm(self.turn_back()),
            "turn_back_minute": self.turn_back() - self.began, "finish": hhmm(self.now + self.left()),
            "finish_minute": self.now + self.left() - self.began, "start": hhmm(self.began), "end": hhmm(self.end),
            "failure": fail, "answer": self.answer, "advice": self.advice(), "options": self.options(),
            "batches": [{"line": b.line, "text": b.text, "state": "done" if i < done else "failed" if failed and i == done
                         else "not run"} for i, b in enumerate(self.scripts["script"])],
            "database": self.database(), "checks_after": self.checks_after, "log": self.log, "ticket": ticket,
            "customer": self.customer_text()}


def replay(n: dict) -> dict:
    clock(n["ticket"]["start"])
    with tempfile.TemporaryDirectory(prefix="night-") as d:
        night = Night(n, Path(d))
        try:
            for a in n["actions"]:
                night.act(a)
            return night.view()
        finally:
            night.db.close()
