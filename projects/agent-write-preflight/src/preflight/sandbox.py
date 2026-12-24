"""A stand-in for a development instance: the Table API over SQLite, with the rule scripts run in V8.

It is not ServiceNow. It answers the few calls the tools use and runs the same scripts the predictor has read, so that a
prediction can be compared with what happened.
"""
import json
import re
import sqlite3
import threading
import time
from functools import cache
from importlib.resources import files

import httpx
from py_mini_racer import JSEvalException, JSOOMException, JSTimeoutException, MiniRacer

from .conditions import EMPTY, YES, Row, atoms, evaluate, parse
from .rules import RuleBook

TIME_LIMIT = 2.0
MEMORY_LIMIT = 64_000_000
NIGHT = "2026-01-15 02:14:00"
AGENT = "agent0account0for0the0sample0000"
PERSON = "service0desk0lead000000000000000"
_NAME = re.compile(r"^[a-z][a-z0-9_]{0,79}$")
_engine = threading.Lock()  # one script engine at a time keeps the memory of the app within its limit


class ScriptStopped(Exception):
    pass


@cache
def _kernel() -> str:
    return files("preflight").joinpath("kernel.js").read_text()


def _js(expression: str, seconds: float = TIME_LIMIT):
    with _engine, MiniRacer() as engine:
        engine.set_hard_memory_limit(MEMORY_LIMIT)
        try:
            engine.eval(_kernel())
            return engine.eval(expression, timeout_sec=seconds)
        except JSTimeoutException as e:
            time.sleep(0.05)  # the engine reports the stop on its own thread; closing it first loses that report
            raise ScriptStopped(f"A rule script ran longer than {seconds:g} seconds and was stopped") from e
        except JSOOMException as e:
            raise ScriptStopped("A rule script used too much memory and was stopped") from e
        except JSEvalException as e:
            raise ScriptStopped(f"The rule scripts could not run: {str(e)[:200]}") from e


def js_matches(query: str, row: dict, user: str = "") -> bool:
    return _js(f"__matches({json.dumps(query)}, {json.dumps(row)}, {json.dumps(user)})")


class Sandbox:
    def __init__(self, book: RuleBook, records: dict[str, list[dict]], roles: list[str], now: str = NIGHT):
        self.book, self.roles, self.now = book, roles, now
        self.lock = threading.RLock()
        self.db = sqlite3.connect(":memory:", check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.columns: dict[str, list[str]] = {}
        self.runs = 0
        self.last: dict = {}
        self.db.execute("CREATE TABLE _outbox (id INTEGER PRIMARY KEY, run INT, kind TEXT, name TEXT, people TEXT, "
                        "subject TEXT, rule TEXT)")
        for table, rows in records.items():
            fields = {f for r in rows for f in r} | {f for t, f in book.labels if t in book.lineage(table)}
            self._create(table, sorted(fields | {"sys_id", "number", "sys_class_name", "sys_mod_count",
                                                 "sys_updated_on"}))
            for r in rows:
                self._put(table, {"sys_class_name": table, "sys_mod_count": "0", "sys_updated_on": now} | r)

    def _create(self, table: str, columns: list[str]) -> None:
        if not all(_NAME.match(c) for c in [table, *columns]):
            raise ValueError("Table and field names are lower case letters, digits and _")
        self.columns[table] = columns
        parts = ", ".join(f"\"{c}\" TEXT DEFAULT ''" for c in columns)
        self.db.execute(f'CREATE TABLE "{table}" ({parts}, PRIMARY KEY (sys_id))')

    def _put(self, table: str, row: dict) -> None:
        for new in [f for f in row if f not in self.columns[table] and _NAME.match(f)]:
            self.db.execute(f"ALTER TABLE \"{table}\" ADD COLUMN \"{new}\" TEXT DEFAULT ''")
            self.columns[table].append(new)
        names = [f for f in row if f in self.columns[table]]
        self.db.execute(f'INSERT OR REPLACE INTO "{table}" ({", ".join(chr(34) + n + chr(34) for n in names)}) '
                        f'VALUES ({", ".join("?" * len(names))})', [str(row[n]) for n in names])

    def rows(self, table: str) -> list[dict]:
        tables = [t for t in self.columns if table in self.book.lineage(t)]
        return [dict(r) for t in tables for r in self.db.execute(f'SELECT * FROM "{t}" ORDER BY number, sys_id')]

    def _known(self, table: str) -> bool:
        return any(table in self.book.lineage(t) for t in self.columns)

    # --- the Table API
    def handle(self, method: str, path: str, params: dict, body: dict | None, user: str = AGENT) -> tuple[int, dict]:
        parts = path.strip("/").split("/")
        if parts[:3] != ["api", "now", "table"] or len(parts) not in (4, 5):
            return _error(404, "Requested URI does not represent any resource", path)
        table, sys_id = parts[3], parts[4] if len(parts) == 5 else ""
        with self.lock:
            if not self._known(table):
                return _error(400, "Invalid table", table)
            if method == "GET":
                return self._read(table, sys_id, params)
            if method == "POST" and not sys_id:
                return self._save(table, "insert", "", body or {}, user)
            if method == "PATCH" and sys_id:
                return self._save(table, "update", sys_id, body or {}, user)
        return _error(405, "Method not supported in the sandbox", method)

    def _read(self, table: str, sys_id: str, params: dict) -> tuple[int, dict]:
        fields = [f for f in params.get("sysparm_fields", "").split(",") if f]

        def shown(row: dict) -> dict:
            return {f: row.get(f, "") for f in fields} if fields else row
        if sys_id:
            row = next((r for r in self.rows(table) if r["sys_id"] == sys_id), None)
            return (200, {"result": shown(row)}) if row else _error(404, "No Record found", sys_id)
        tree = parse(params.get("sysparm_query", ""))
        bad = [a for a in atoms(tree) if a[0] == "unknown" or "." in a[1]]
        if bad:
            return _error(400, "Query not supported in the sandbox", str(bad[0][1]))
        try:
            limit = min(max(int(params.get("sysparm_limit", 1000)), 1), 1000)
        except ValueError:
            return _error(400, "Invalid sysparm_limit", params["sysparm_limit"][:40])
        found = [r for r in self.rows(table) if evaluate(tree, Row(r, EMPTY), user=AGENT) == YES]
        return 200, {"result": [shown(r) for r in found[:limit]]}

    def _may(self, table: str, column: str, operation: str) -> bool:
        rules = [a for a in self.book.access if a.table in self.book.lineage(table) and a.operation == operation
                 and a.field == column]
        return not rules or "admin" in self.roles or any(not a.roles or a.roles & set(self.roles) for a in rules)

    def _save(self, table: str, op: str, sys_id: str, body: dict, user: str) -> tuple[int, dict]:
        if op == "insert" and table not in self.columns:
            return _error(400, "Invalid table", table)
        if op == "update":
            row = next((r for r in self.rows(table) if r["sys_id"] == sys_id), None)
            if not row:
                return _error(404, "No Record found", sys_id)
            table = row["sys_class_name"] or table
        if user == AGENT:
            if not self._may(table, "", "create" if op == "insert" else "write"):
                return _error(403, "Insufficient rights", f"The account may not write to {table}")
            body = {k: v for k, v in body.items() if self._may(table, k, "write") and self._may(table, "*", "write")}
        values = {k: "" if v is None else str(v) for k, v in body.items()}
        unknown = [k for k in values if k not in self.columns[table]]
        if unknown:
            return _error(400, "Field not in the sandbox", ", ".join(unknown)[:200])
        try:
            result = self._run(table, op, sys_id, values, user)
        except ScriptStopped as e:
            self.last = {"effects": [], "errors": [{"rule": "", "message": str(e)}], "fatal": str(e)}
            return _error(422, "Operation Failed", str(e))
        if result["fatal"]:
            return _error(422, "Operation Failed", result["fatal"])
        if not result["sys_id"]:
            stop = next((e for e in reversed(result["effects"]) if e["kind"] == "abort"), {})
            return _error(403, "Operation Failed", f"Operation against file '{table}' was aborted by "
                                                   f"'{stop.get('name', 'a rule')}'. {stop.get('message', '')}".strip())
        saved = next((r for r in self.rows(table) if r["sys_id"] == result["sys_id"]), {})
        return (201 if op == "insert" else 200), {"result": saved}

    def _run(self, table: str, op: str, sys_id: str, values: dict, user: str) -> dict:
        self.runs += 1
        b = self.book
        world = {
            "tables": {t: {r["sys_id"]: r for r in map(dict, self.db.execute(f'SELECT * FROM "{t}"'))}
                       for t in self.columns},
            "parents": b.parents, "references": {f"{t}.{f}": to for (t, f), to in b.references.items()},
            "rules": [{"name": r.name, "table": r.table, "when": r.when, "ops": sorted(r.ops), "query": r.query,
                       "condition": r.condition_script, "script": r.script, "aborts": r.aborts,
                       "template": [[a[1], a[3]] for a in atoms(parse(r.template)) if a[0] == "atom" and a[2] == "="]}
                      for r in b.business if not r.needs_role],
            "policies": [{"name": p.name, "table": p.table, "inherit": p.inherit, "query": p.query, "fields": p.fields}
                         for p in b.data if p.soap],
            "notifications": [{"name": n.name, "table": n.table, "event": n.event, "ops": sorted(n.ops),
                               "query": n.query, "recipient_fields": n.recipient_fields, "users": n.users,
                               "groups": n.groups, "parm1": n.parm1, "parm2": n.parm2, "subject": n.subject}
                              for n in b.notifications],
            "includes": b.scripts.includes, "user": user, "roles": self.roles if user == AGENT else ["admin"],
            "now": self.now, "seed": f"{self.runs:024d}",
        }
        write = {"table": table, "op": op, "sys_id": sys_id, "values": values}
        result = json.loads(_js(f"__run({json.dumps(world)}, {json.dumps(write)})"))
        self.last = result
        if result["fatal"]:
            return result
        with self.db:
            for change in result["changes"]:
                if change["op"] == "delete":
                    self.db.execute(f'DELETE FROM "{_checked(change["table"], self.columns)}" WHERE sys_id = ?',
                                    (change["sys_id"],))
            for key, row in result["rows"].items():
                self._put(_checked(key.split("/")[0], self.columns), row)
            for e in result["effects"]:
                if e["kind"] in ("email", "rest"):
                    self.db.execute("INSERT INTO _outbox (run, kind, name, people, subject, rule) VALUES (?,?,?,?,?,?)",
                                    (self.runs, e["kind"], e["name"], ",".join(e.get("people", [])),
                                     e.get("subject", ""), e["rule"]))
        return result

    def outbox(self) -> list[dict]:
        with self.lock:
            return [dict(r) for r in self.db.execute("SELECT * FROM _outbox ORDER BY id DESC LIMIT 100")]

    def transport(self, user: str = AGENT) -> httpx.BaseTransport:
        """The sandbox as an HTTP transport, so the gate sends it the same requests a real instance would get."""
        def answer(request: httpx.Request) -> httpx.Response:
            body = json.loads(request.content) if request.content else None
            status, reply = self.handle(request.method, request.url.path, dict(request.url.params), body, user)
            return httpx.Response(status, json=reply)
        return httpx.MockTransport(answer)


def _checked(table: str, known: dict) -> str:
    if table not in known:
        raise ScriptStopped("A script wrote to a table that is not in the sandbox")
    return table


def _error(status: int, message: str, detail: str) -> tuple[int, dict]:
    return status, {"error": {"message": message, "detail": detail}, "status": "failure"}

