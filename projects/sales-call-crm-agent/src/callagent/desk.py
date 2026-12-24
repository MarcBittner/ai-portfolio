"""The agent's own journal, and the steps from a call to the CRM. One workspace for each visitor."""
import json
import re
import sqlite3
import threading
import time
from collections import defaultdict
from contextlib import closing, contextmanager
from datetime import UTC, date, datetime

import httpx

from . import checks, crm, reader, score, text

CALLS = json.loads((score.DATA / "calls.json").read_text())
MAX_WORKSPACES = 200
CRM_TIMEOUT = 1.0
RULES = {"min_right": 90, "min_cases": 8}
RULES_NAME = "plain rules"
RULES_SCORE = score.score([(c, reader.by_rules(c)) for c in score.PAST])
locks: dict[str, threading.RLock] = defaultdict(threading.RLock)


class Refused(Exception):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status, self.message = status, message


def connect() -> sqlite3.Connection:
    c = sqlite3.connect(crm.folder() / "agent.db", timeout=5, isolation_level=None)
    c.row_factory = sqlite3.Row
    return c


def init() -> None:
    crm.init()
    with closing(connect()) as c:
        c.executescript("""PRAGMA journal_mode=WAL;
        CREATE TABLE IF NOT EXISTS workspaces (id TEXT PRIMARY KEY, used REAL, rules TEXT);
        CREATE TABLE IF NOT EXISTS calls (ws TEXT, id TEXT, body TEXT, PRIMARY KEY (ws, id));
        CREATE TABLE IF NOT EXISTS runs (ws TEXT, call TEXT, reader TEXT, kind TEXT, note TEXT, PRIMARY KEY (ws, call));
        CREATE TABLE IF NOT EXISTS changes (id INTEGER PRIMARY KEY, ws TEXT, call TEXT, field TEXT, value TEXT, title TEXT,
            quote TEXT, before TEXT, version INT, result TEXT, proposed TEXT, state TEXT, who TEXT, key TEXT, note TEXT,
            crm_task INT);
        CREATE TABLE IF NOT EXISTS decisions (ws TEXT, kind TEXT, field TEXT, call TEXT, quote TEXT, ok INT,
            PRIMARY KEY (ws, kind, field, call, quote));
        CREATE TABLE IF NOT EXISTS log (id INTEGER PRIMARY KEY, ws TEXT, at TEXT, call TEXT, who TEXT, what TEXT,
            detail TEXT);
        CREATE TABLE IF NOT EXISTS model_score (id INT PRIMARY KEY, at TEXT, body TEXT);""")


TABLES = ("calls", "runs", "changes", "decisions", "log")


class Desk:
    """All work for one visitor. `api` is the HTTP client of the CRM."""

    def __init__(self, ws: str, api: httpx.Client):
        self.ws, self.api = ws, api

    @contextmanager
    def open(self):
        with locks[self.ws], closing(connect()) as c:
            if not c.execute("SELECT 1 FROM workspaces WHERE id=?", (self.ws,)).fetchone():
                self._fill(c)
            c.execute("UPDATE workspaces SET used=? WHERE id=?", (time.time(), self.ws))
            yield c

    def _fill(self, c):
        for t in TABLES:
            c.execute(f"DELETE FROM {t} WHERE ws=?", (self.ws,))
        crm.fill(self.ws)
        c.execute("INSERT OR REPLACE INTO workspaces VALUES (?,?,?)", (self.ws, time.time(), json.dumps(RULES)))
        for call in CALLS:
            c.execute("INSERT INTO calls VALUES (?,?,?)", (self.ws, call["id"], json.dumps(call)))
            self._propose(c, call, reader.by_rules(call), "rules", RULES_NAME, "")
        old = c.execute("SELECT id FROM workspaces ORDER BY used DESC LIMIT -1 OFFSET ?", (MAX_WORKSPACES,)).fetchall()
        for row in old:
            for t in TABLES:
                c.execute(f"DELETE FROM {t} WHERE ws=?", (row["id"],))
            c.execute("DELETE FROM workspaces WHERE id=?", (row["id"],))
            crm.drop(row["id"])

    def reset(self):
        with locks[self.ws], closing(connect()) as c:
            self._fill(c)

    # reading

    def _call(self, c, call_id: str) -> dict:
        row = c.execute("SELECT body FROM calls WHERE ws=? AND id=?", (self.ws, call_id)).fetchone()
        if not row:
            raise Refused(404, "This call is not here any more. The sample data was loaded again.")
        return json.loads(row["body"])

    def _record(self, deal: str) -> dict:
        try:
            r = self.api.get(f"/{self.ws}/deals/{deal}", timeout=CRM_TIMEOUT * 3)
            r.raise_for_status()
            return r.json()
        except httpx.HTTPError as e:
            raise Refused(424, "The CRM does not answer. Nothing was changed. Try again in a moment.") from e

    def _log(self, c, call: str, who: str, what: str, detail: str = ""):
        at = datetime.now(UTC).strftime("%Y-%m-%d %H:%M:%S")
        c.execute("INSERT INTO log (ws, at, call, who, what, detail) VALUES (?,?,?,?,?,?)",
                  (self.ws, at, call, who, what, detail))

    def _propose(self, c, call: dict, proposals: list[dict], kind: str, name: str, note: str, record: dict | None = None):
        if record is None:
            deal = next(d for d in crm.DEALS if d["id"] == call["deal_id"])
            record = {"fields": {f: {"value": deal[f], "version": 1} for f in crm.SET}, "tasks": []}
        now = {f: v["value"] for f, v in record["fields"].items()}
        c.execute("DELETE FROM changes WHERE ws=? AND call=? AND state NOT IN ('saved', 'undone')", (self.ws, call["id"]))
        c.execute("INSERT OR REPLACE INTO runs VALUES (?,?,?,?,?)", (self.ws, call["id"], name, kind, note))
        order = list(checks.FIELDS)
        for p in sorted(proposals, key=lambda p: order.index(p["field"]) if p["field"] in order else 99):
            r = checks.check(p, call, now)
            value = checks.clean_value(p["field"], p["value"]) or p["value"]
            before, version = now.get(p["field"], ""), record["fields"].get(p["field"], {}).get("version", 0)
            state = "proposed"
            if p["field"] == "task":
                if c.execute("SELECT 1 FROM changes WHERE ws=? AND call=? AND field='task' AND value=? AND state IN "
                             "('saved', 'undone') AND json_extract(result, '$.line') IS ?",
                             (self.ws, call["id"], value, r["line"])).fetchone():
                    continue
            elif not r["blocked"] and value == before:
                state = "same"
            c.execute("INSERT INTO changes (ws, call, field, value, title, quote, before, version, result, proposed, state,"
                      " who, note) VALUES (?,?,?,?,?,?,?,?,?,?,?,'','')",
                      (self.ws, call["id"], p["field"], value, p.get("title", ""), p["quote"], before, version,
                       json.dumps(r), value, state))
        self._log(c, call["id"], "Agent", f"Read the call with {name}", note)

    def run(self, call_id: str, use_model: bool):
        with self.open() as c:
            call = self._call(c, call_id)
            self._no_open_save(c, call_id)
        note = ""
        try:
            if not use_model:
                raise reader.NoModel("")
            proposals, name = reader.by_model(call)
            kind = "model"
        except reader.NoModel as e:
            proposals, name, kind, note = reader.by_rules(call), RULES_NAME, "rules", str(e)
        with self.open() as c:
            self._no_open_save(c, call_id)
            self._propose(c, self._call(c, call_id), proposals, kind, name, note, self._record(call["deal_id"]))

    def _no_open_save(self, c, call_id: str):
        if c.execute("SELECT 1 FROM changes WHERE ws=? AND call=? AND state='unknown'", (self.ws, call_id)).fetchone():
            raise Refused(409, "One save got no answer from the CRM. Press “Finish the save” first.")

    def add_call(self, title: str, day: str, deal: str, ours: str, raw: str) -> str:
        try:
            date.fromisoformat(day)
        except ValueError as e:
            raise Refused(422, "Give the day of the call. Words like “Friday” are counted from it.") from e
        if deal not in {d["id"] for d in crm.DEALS}:
            raise Refused(422, "Choose the deal this call belongs to.")
        try:
            lines = text.parse_call(raw, ours)
        except ValueError as e:
            raise Refused(422, str(e)) from e
        with self.open() as c:
            n = [int(r["id"][4:]) for r in c.execute("SELECT id FROM calls WHERE ws=? AND id LIKE 'own-%'", (self.ws,))]
            if len(n) >= 10:
                raise Refused(422, "Ten own calls are the most. “Reset sample data” clears them.")
            call = {"id": f"own-{max(n, default=0) + 1}", "title": title.strip() or "Your own call", "date": day,
                    "deal_id": deal, "lines": lines}
            c.execute("INSERT INTO calls VALUES (?,?,?)", (self.ws, call["id"], json.dumps(call)))
            self._propose(c, call, reader.by_rules(call), "rules", RULES_NAME, "", self._record(deal))
        return call["id"]

    # what the reader earned

    def scores(self, c, kind: str) -> dict | None:
        base = RULES_SCORE if kind == "rules" else model_score(c)
        if base is None:
            return None
        s = json.loads(json.dumps(base))
        for r in c.execute("SELECT field, ok FROM decisions WHERE ws=? AND kind=?", (self.ws, kind)):
            f = s["fields"][r["field"]]
            f["right" if r["ok"] else "wrong"] += 1
            f["added"] = f.get("added", 0) + 1
        for f in s["fields"].values():
            f["worst"] = score.worst_case(f["right"], f["wrong"])
        return s

    def _verdict(self, row, s: dict | None, rules: dict) -> tuple[str, list[str]]:
        return checks.verdict(row["field"], json.loads(row["result"]), s["fields"].get(row["field"]) if s else None, rules)

    def _context(self, c, call_id: str):
        run = c.execute("SELECT * FROM runs WHERE ws=? AND call=?", (self.ws, call_id)).fetchone()
        rules = json.loads(c.execute("SELECT rules FROM workspaces WHERE id=?", (self.ws,)).fetchone()["rules"])
        return run, rules, self.scores(c, run["kind"] if run else "rules")

    def _judge(self, c, row, kind: str, ok: bool):
        """A person's decision on a change that was clear in the call counts as one more past case."""
        r = json.loads(row["result"])
        if not r["blocked"] and not r["reasons"]:
            c.execute("INSERT OR REPLACE INTO decisions VALUES (?,?,?,?,?,?)",
                      (self.ws, kind, row["field"], row["call"], row["quote"], int(ok)))

    # a person decides

    def _change(self, c, change_id: int):
        row = c.execute("SELECT * FROM changes WHERE ws=? AND id=?", (self.ws, change_id)).fetchone()
        if not row:
            raise Refused(404, "This change is not here any more. The call was read again or the data was reset.")
        return row

    def decide(self, change_id: int, action: str, value: str = "", title: str = "") -> str:
        with self.open() as c:
            row = self._change(c, change_id)
            run, rules, s = self._context(c, row["call"])
            how, _ = self._verdict(row, s, rules)
            if row["state"] not in ("proposed", "approved", "rejected", "conflict"):
                raise Refused(409, "This change is already saved or on its way.")
            if how == "refused":
                raise Refused(409, "The checks refused this change. A person can still make it in the CRM.")
            label = checks.FIELDS[row["field"]]["label"]
            if action == "reject":
                c.execute("UPDATE changes SET state='rejected', who='You', note='' WHERE id=?", (change_id,))
                if row["state"] != "conflict":
                    self._judge(c, row, run["kind"], False)
                self._log(c, row["call"], "You", f"Rejected {label}", checks.show(row["field"], row["value"]))
                return row["call"]
            new = checks.clean_value(row["field"], value or row["value"])
            if new is None or new in checks.CLOSED:
                raise Refused(422, f"“{value[:40]}” is not a value for {label}.")
            new_title = " ".join(title.split())[:200] or row["title"]
            version, before = row["version"], row["before"]
            if row["state"] == "conflict":
                now = self._record(self._call(c, row["call"])["deal_id"])["fields"][row["field"]]
                version, before = now["version"], now["value"]
            else:
                self._judge(c, row, run["kind"], new == row["proposed"])
            quote, result = row["quote"], row["result"]
            if new != row["value"] and row["field"] != "task":
                call = self._call(c, row["call"])
                quote, line = checks.where_said(row["field"], new, call)
                result = json.dumps(json.loads(result) | {"line": line})
            c.execute("UPDATE changes SET state='approved', who='You', value=?, title=?, version=?, before=?, quote=?, "
                      "result=?, note='' WHERE id=?", (new, new_title, version, before, quote, result, change_id))
            self._log(c, row["call"], "You", f"Approved {label}", checks.show(row["field"], new))
            return row["call"]

    def edit_record(self, deal: str, field: str, value: str):
        """A person at work in the CRM, at the same time as the agent."""
        new = checks.clean_value(field, value) if field in crm.SET else None
        if field == "email_permission" and value == "Allowed":
            new = value
        if new is None or new in checks.CLOSED:
            raise Refused(422, f"“{value[:40]}” is not a value for this field.")
        with self.open() as c:
            now = self._record(deal)["fields"][field]
            self._write(deal, {"key": f"person:{field}:{now['version']}", "by": "Sales rep", "field": field, "value": new,
                               "if_version": now["version"]})
            self._log(c, "", "Sales rep", f"Changed {checks.FIELDS[field]['label']} in the CRM",
                      f"{checks.show(field, now['value'])} → {checks.show(field, new)}")

    # saving

    def _write(self, deal: str, body: dict) -> httpx.Response:
        return self.api.post(f"/{self.ws}/deals/{deal}", json=body, timeout=CRM_TIMEOUT)

    def _key(self, row, line) -> str:
        if row["field"] == "task":
            return f"{row['call']}:task:{row['value']}:line{line}"
        return f"{row['call']}:{row['field']}:{row['value']}:v{row['version']}"

    def save(self, call_id: str, lose_answer: bool = False) -> None:
        """Saves what is allowed, one change at a time. Stops at the first save without an answer."""
        with self.open() as c:
            call = self._call(c, call_id)
            _, rules, s = self._context(c, call_id)
            todo = []
            for row in c.execute("SELECT * FROM changes WHERE ws=? AND call=? ORDER BY state!='unknown', id",
                                 (self.ws, call_id)).fetchall():
                if row["state"] in ("approved", "unknown"):
                    todo.append((row, row["who"] or "Agent"))
                elif row["state"] == "proposed" and self._verdict(row, s, rules)[0] == "alone":
                    todo.append((row, "Agent"))
            if not todo:
                raise Refused(409, "Nothing to save. Approve a change first, or run the agent again.")
            lose_on = next((r["id"] for r, _ in todo if r["field"] == "task"), todo[0][0]["id"]) if lose_answer else None
            for row, who in todo:
                self._save_one(c, call, row, who, row["id"] == lose_on)

    def _save_one(self, c, call: dict, row, who: str, lose: bool):
        f, label = row["field"], checks.FIELDS[row["field"]]["label"]
        key = row["key"] or self._key(row, json.loads(row["result"])["line"])
        # Written down before the CRM is called: if this process dies here, the change is found as "no answer".
        c.execute("UPDATE changes SET state='unknown', who=?, key=?, note='' WHERE id=?", (who, key, row["id"]))
        body = {"key": key, "by": "Agent" if who == "Agent" else "Agent, approved by you", "field": f, "value": row["value"],
                "title": row["title"], "if_version": None if f == "task" else row["version"], "lose_answer": lose}
        words = row["title"] if f == "task" else f"{checks.show(f, row['before'])} → {checks.show(f, row['value'])}"
        try:
            r = self._write(call["deal_id"], body)
        except httpx.ConnectError as e:
            c.execute("UPDATE changes SET state=?, key=NULL WHERE id=?",
                      ("unknown" if row["state"] == "unknown" else "approved" if who == "You" else "proposed", row["id"]))
            raise Refused(424, "The CRM cannot be reached. The rest is still waiting here.") from e
        except httpx.HTTPError as e:
            c.execute("UPDATE changes SET note='The CRM gave no answer. It may or may not be saved.' WHERE id=?", (row["id"],))
            self._log(c, call["id"], who, f"No answer from the CRM for {label}", words)
            raise Refused(424, f"The CRM did not answer while saving {label}. Nobody knows yet if it was saved, "
                               "so the agent stopped here.") from e
        if r.status_code == 409:
            now = r.json()["detail"]
            note = (f"{now['by']} changed this to {checks.show(f, now['value'])} after the agent read it. "
                    "It was not overwritten.")
            c.execute("UPDATE changes SET state='conflict', key=NULL, note=? WHERE id=?", (note, row["id"]))
            self._log(c, call["id"], who, f"Did not overwrite {label}", note)
        elif r.status_code != 200:
            c.execute("UPDATE changes SET state='proposed', key=NULL, note='The CRM refused this change.' WHERE id=?",
                      (row["id"],))
            self._log(c, call["id"], who, f"The CRM refused {label}", words)
        else:
            d = r.json()
            note = "The CRM already had it from the first try. It was not saved twice." if d.get("already") else ""
            c.execute("UPDATE changes SET state='saved', note=?, crm_task=? WHERE id=?", (note, d.get("task"), row["id"]))
            self._log(c, call["id"], who, f"Saved {label}", words + (f". {note}" if note else ""))

    def undo(self, change_id: int) -> str:
        with self.open() as c:
            row = self._change(c, change_id)
            if row["state"] != "saved":
                raise Refused(409, "Only a saved change can be undone.")
            run = c.execute("SELECT kind FROM runs WHERE ws=? AND call=?", (self.ws, row["call"])).fetchone()
            deal, label = self._call(c, row["call"])["deal_id"], checks.FIELDS[row["field"]]["label"]
            try:
                if row["field"] == "task":
                    self.api.delete(f"/{self.ws}/tasks/{row['crm_task']}", timeout=CRM_TIMEOUT).raise_for_status()
                else:
                    r = self._write(deal, {"key": f"undo:{row['id']}", "by": "Sales rep", "field": row["field"],
                                           "value": row["before"], "if_version": row["version"] + 1})
                    if r.status_code == 409:
                        raise Refused(409, "Somebody changed this field after the agent. It was left as it is.")
                    r.raise_for_status()
            except httpx.HTTPError as e:
                raise Refused(424, "The CRM did not answer. Press “Undo” again.") from e
            c.execute("UPDATE changes SET state='undone', note='You took this back.' WHERE id=?", (change_id,))
            if row["who"] == "Agent":
                self._judge(c, row, run["kind"], False)
            self._log(c, row["call"], "You", f"Undid {label}", "Counts as a wrong case for this reader."
                      if row["who"] == "Agent" else "")
            return row["call"]

    def set_rules(self, min_right: int, min_cases: int):
        with self.open() as c:
            c.execute("UPDATE workspaces SET rules=? WHERE id=?",
                      (json.dumps({"min_right": min_right, "min_cases": min_cases}), self.ws))
            self._log(c, "", "You", "Changed the rule", f"right in {min_right}% of at least {min_cases} clear cases")

    # what the screen shows

    def state(self, call_id: str = "") -> dict:
        with self.open() as c:
            calls = [json.loads(r["body"]) for r in c.execute("SELECT body FROM calls WHERE ws=? ORDER BY rowid", (self.ws,))]
            call = next((x for x in calls if x["id"] == call_id), calls[0])
            run, rules, s = self._context(c, call["id"])
            rows = []
            for row in c.execute("SELECT * FROM changes WHERE ws=? AND call=? ORDER BY id", (self.ws, call["id"])):
                r, (how, why) = json.loads(row["result"]), self._verdict(row, s, rules)
                f = row["field"]
                rows.append({"id": row["id"], "field": f, "label": checks.FIELDS.get(f, {}).get("label", f),
                             "value": row["value"], "shown": checks.show(f, row["value"]) if checks.clean_value(f, row["value"])
                             else row["value"], "title": row["title"], "quote": row["quote"], "line": r["line"],
                             "before": checks.show(f, row["before"]) if f in crm.SET else "", "verdict": how, "why": why,
                             "others": [{"value": v, "shown": checks.show(f, v)} for v in r["others"]],
                             "state": row["state"], "who": row["who"], "note": row["note"]})
            record = self._record(call["deal_id"])
            return {"calls": [{"id": x["id"], "title": x["title"], "date": x["date"]} for x in calls], "call": call,
                    "account": next(d["account"] for d in crm.DEALS if d["id"] == call["deal_id"]),
                    "deals": [{"id": d["id"], "account": d["account"]} for d in crm.DEALS],
                    "reader": {"kind": run["kind"], "name": run["reader"], "note": run["note"]}, "changes": rows,
                    "record": [{"field": f, "label": checks.FIELDS[f]["label"], **record["fields"][f],
                                "shown": checks.show(f, record["fields"][f]["value"])} for f in crm.SET],
                    "tasks": record["tasks"], "rules": rules, "model": reader.configured(), "sent": reader.sent_to_model(call),
                    "scores": {k: self._table(c, k) for k in ("rules", "model")},
                    "log": [dict(r) for r in c.execute("SELECT at, call, who, what, detail FROM log WHERE ws=? ORDER BY id DESC"
                                                       " LIMIT 100", (self.ws,))]}

    def _table(self, c, kind: str) -> dict | None:
        s = self.scores(c, kind)
        if not s:
            return None
        rules = json.loads(c.execute("SELECT rules FROM workspaces WHERE id=?", (self.ws,)).fetchone()["rules"])
        clear = {"blocked": False, "reasons": []}
        fields = []
        for f, v in s["fields"].items():
            how, why = checks.verdict(f, clear, v, rules)
            fields.append({"field": f, "label": checks.FIELDS[f]["label"], "alone": how == "alone", "why": why[0], **v})
        labels = {f: checks.FIELDS[f]["label"] for f in checks.FIELDS}
        return {"fields": fields, "calls": s["calls"], "at": s.get("at", ""), "name": s.get("name", RULES_NAME),
                "cases": [x | {"label": labels[x["field"]]} for x in s["cases"]]}


def model_score(c) -> dict | None:
    row = c.execute("SELECT at, body FROM model_score WHERE id=1").fetchone()
    return json.loads(row["body"]) | {"at": row["at"]} if row else None


def valid_workspace(ws: str) -> bool:
    return bool(re.fullmatch(r"[a-z0-9]{8,40}", ws))
