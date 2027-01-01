"""The evidence record: originals kept as they came in, and a list that only grows."""

import io
import json
import sqlite3
import threading
import time
import zipfile
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from importlib import resources

from slipcheck import cases, judge, verify

CASE = 1142
# The case's own clock: the record starts on the Monday of the alert and runs in real seconds.
START = datetime(2026, 11, 16, 17, 5, tzinfo=UTC)
MAX_VISITORS, MAX_LINES = 500, 300
YOU, PAGE = "security manager (you)", "this page"
VERDICTS = {"slip": "Slip", "repeat": "Repeat", "nothing_wrong": "Nothing to coach", "hr_legal": "HR and Legal",
            "not_recorded": "The record does not say"}


class Full(Exception):
    pass


class Store:
    def __init__(self, path):
        self.path = str(path)
        self.lock = threading.Lock()
        folder = resources.files("slipcheck").joinpath("data", "case1142")
        with self.db() as db:
            db.executescript("""
                drop table if exists original; drop table if exists practice;
                drop table if exists visit; drop table if exists line;
                create table original (item text primary key, body blob, sha256 text);
                create table practice (n integer primary key, spec text);
                create table visit (visitor text primary key, window integer, started real, seen real);
                create table line (visitor text, seq integer, body text, primary key (visitor, seq));
            """)
            for item in sorted(folder.iterdir(), key=lambda p: p.name):
                if item.name.endswith(".json"):
                    body = item.read_bytes()
                    db.execute("insert into original values (?,?,?)", (item.name, body, verify.fingerprint(body)))
            db.executemany("insert into practice values (?,?)", [(s["n"], json.dumps(s)) for s in cases.load()])

    @contextmanager
    def db(self):
        connection = sqlite3.connect(self.path, timeout=10)
        try:
            with connection:
                yield connection
        finally:
            connection.close()

    def practice(self, window):
        with self.db() as db:
            specs = [json.loads(s) for (s,) in db.execute("select spec from practice order by n")]
        return [{"n": s["n"], "title": s["title"], "right": s["expect"], "why": s["why"],
                 "rule": judge.judge(cases.build(s), window)["verdict"]} for s in specs]

    def originals(self):
        with self.db() as db:
            return db.execute("select item, body, sha256 from original order by item").fetchall()

    def visit(self, visitor):
        with self.db() as db:
            return db.execute("select window, started from visit where visitor=?", (visitor,)).fetchone()

    def lines(self, visitor):
        with self.db() as db:
            rows = db.execute("select body from line where visitor=? order by seq", (visitor,))
            return [json.loads(body) for (body,) in rows]

    def append(self, visitor, started, new):
        """new: (who, did, item, item_sha256, note) tuples, chained to the last line."""
        lines = self.lines(visitor)
        if len(lines) + len(new) > MAX_LINES:
            raise Full
        previous = lines[-1]["hash"] if lines else "0" * 64
        now = START + timedelta(seconds=int(time.time() - started))
        with self.db() as db:
            for seq, (who, did, item, sha, note) in enumerate(new, len(lines) + 1):
                line = {"seq": seq, "utc": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
                        "pacific": now.astimezone(judge.OFFICE).strftime("%Y-%m-%d %H:%M:%S"),
                        "who": who, "did": did, "item": item, "item_sha256": sha, "note": note, "prev": previous}
                line["hash"] = previous = verify.line_fingerprint(line)
                db.execute("insert into line values (?,?,?)", (visitor, seq, json.dumps(line)))

    def work(self, visitor, window):
        with self.lock:
            before = self.visit(visitor)
            if before and before[0] == window:
                return
            started = before[1] if before else time.time()
            result = judge.judge(judge.load_main(), window)
            new = []
            if not before:
                new += [(PAGE, "collected", item, sha, "kept unchanged") for item, _, sha in self.originals()]
                new.append((PAGE, "made a working copy", "all items", "", "every step below reads the copy"))
                new.append((YOU, "pressed Work this alert", f"case {CASE}", "", f"rule: {judge.WINDOWS[window]}"))
            else:
                new.append((YOU, "changed the rule", f"case {CASE}", "", f"rule: {judge.WINDOWS[window]}"))
            new.append((PAGE, "judged", f"case {CASE}", "",
                        f"{VERDICTS[result['verdict']]}: {result['lines']} alert lines are {result['mails']} mails"))
            new += [(PAGE, "prepared a note, not sent", f"note to the {n['kind']}",
                     verify.fingerprint(n["text"].encode()), f"to {n['to']}") for n in result["notes"]]
            self.append(visitor, started, new)
            with self.db() as db:
                db.execute("insert or replace into visit values (?,?,?,?)", (visitor, window, started, time.time()))
                stale = db.execute("select visitor from visit order by seen desc limit -1 offset ?", (MAX_VISITORS,))
                for (old,) in stale.fetchall():
                    db.execute("delete from visit where visitor=?", (old,))
                    db.execute("delete from line where visitor=?", (old,))

    def reset(self, visitor):
        with self.lock, self.db() as db:
            db.execute("delete from visit where visitor=?", (visitor,))
            db.execute("delete from line where visitor=?", (visitor,))

    def view(self, visitor):
        lines = self.lines(visitor)
        if not lines:
            return None
        collected = {x["item"]: x["utc"] for x in lines if x["did"] == "collected"}
        originals = [{"item": item, "sha256": sha, "collected_utc": collected[item]} for item, _, sha in
                     self.originals()]
        return {"case": CASE, "originals": originals, "entries": lines, "last_fingerprint": lines[-1]["hash"]}

    def download(self, visitor):
        with self.lock:
            started = self.visit(visitor)
            if not started:
                return None
            if len(self.lines(visitor)) < MAX_LINES:
                self.append(visitor, started[1], [(YOU, "downloaded the record", f"case {CASE}", "", "ZIP")])
            doc = self.view(visitor)
        out = io.BytesIO()
        with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zipped:
            for item, body, _ in self.originals():
                zipped.writestr(f"originals/{item}", body)
            zipped.writestr("record.json", json.dumps(doc, indent=1, ensure_ascii=False))
            zipped.writestr("verify.py", resources.files("slipcheck").joinpath("verify.py").read_bytes())
        return out.getvalue()


def client_answer(entries):
    """What may be said to a client who asks about incidents in the last 12 months."""
    decision = next((e for e in reversed(entries) if e.get("kind") == "legal_decision"), None)
    if not decision:
        return {"held": True, "answer": f"HELD. Do not send No. Legal has not decided on case {CASE} yet."}
    if decision["incident"]:
        text = ("Yes. In the last 12 months we had one incident with client data. We can tell you whether it "
                "involved your data.")
    else:
        text = (f"No. One mail was reviewed in the last 12 months, and on {decision['date']} Legal decided it was "
                "not a security incident.")
    return {"held": False, "answer": text}


def audit_answer(lines, result):
    pressed = next(x for x in lines if x["did"] == "pressed Work this alert")
    prepared = [f"a note to the {n['kind']} was prepared" for n in result["notes"]]
    notes = "the notes being sent, " if result["notes"] else ""
    return {
        "answer": (f"Alert of November 16, case {CASE}. Reviewed by the security manager on {pressed['pacific'][:16]} "
                   f"Pacific. Followed: judged {VERDICTS[result['verdict']]}"
                   f"{'; ' + ' and '.join(prepared) if prepared else ''}. Still open: {notes}the sender's answer, "
                   "proof of deletion, any talk with the manager, and Legal's decision.")
    }
