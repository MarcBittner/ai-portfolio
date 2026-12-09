"""The control plane: provision app databases, change plans, and run the misbehaving-app drills."""

from __future__ import annotations

import itertools
import threading
from collections import OrderedDict
from dataclasses import asdict

from . import llm
from .engine import AppDatabase

MAX_APPS = 5
MAX_SESSIONS = 40
NEIGHBOUR = "poll-bot"

DRILLS = {
    "runaway": "WITH RECURSIVE n(x) AS (SELECT 1 UNION ALL SELECT x + 1 FROM n) SELECT count(*) FROM n",
    "cross_tenant": "ATTACH DATABASE '/var/data/poll-bot.db' AS neighbour",
}


class Workspace:
    def __init__(self):
        self.apps: OrderedDict[str, AppDatabase] = OrderedDict()
        self.lock = threading.Lock()
        self.ids = itertools.count(1)
        neighbour = self._add(NEIGHBOUR, "pro")
        for statement in llm.template("poll"):
            neighbour.execute(statement)
        neighbour.seed()

    def _add(self, name: str, plan: str) -> AppDatabase:
        app = AppDatabase(f"app-{next(self.ids)}", name, plan)
        self.apps[app.id] = app
        return app

    def provision(self, name: str, description: str, visitor: str = "") -> dict:
        schema = llm.design(description, visitor)
        with self.lock:
            if len(self.apps) >= MAX_APPS:
                # The oldest app that is not the neighbour makes room.
                oldest = next(k for k, a in self.apps.items() if a.name != NEIGHBOUR)
                del self.apps[oldest]
            app = self._add(name, "free")
        for statement in schema.statements:
            app.execute(statement)
        app.seed()
        return {"app": app.usage(), "schema": asdict(schema)}

    def neighbour_check(self) -> dict:
        app = next(a for a in self.apps.values() if a.name == NEIGHBOUR)
        result = app.execute("SELECT count(*) FROM votes")
        return {"name": app.name, "ok": result.ok, "ms": result.ms}

    def drill(self, app: AppDatabase, kind: str) -> dict:
        if kind in DRILLS:
            sql = DRILLS[kind]
            result = app.query(sql)
            out = {"sql": sql, "summary": result.message, "code": result.code, "ms": result.ms}
        elif kind == "fill_disk":
            out = self._fill(app)
        elif kind == "burst":
            results = [app.query("SELECT 1") for _ in range(60)]
            served = sum(r.ok for r in results)
            limited = [r for r in results if r.code == "rate_limited"]
            retry = limited[0].retry_after if limited else 0
            out = {"sql": "SELECT 1   -- sent 60 times at once", "code": "rate_limited" if limited else "ok",
                   "summary": f"{served} served, {len(limited)} refused with 429; retry after {retry} s"}
        else:
            raise KeyError(kind)
        return {**out, "app": app.usage(), "neighbour": self.neighbour_check()}

    def _fill(self, app: AppDatabase) -> dict:
        sql = "INSERT INTO uploads (body) VALUES (randomblob(16000))"
        app.execute("CREATE TABLE IF NOT EXISTS uploads (id INTEGER PRIMARY KEY, body BLOB)")
        written, last = 0, None
        for _ in range(200):
            last = app.execute(sql)
            if not last.ok:
                break
            written += 1
        assert last is not None
        return {"sql": sql + "   -- repeated until it fails", "code": last.code,
                "summary": f"{written} uploads written, then: {last.message}" if not last.ok else f"{written} uploads written"}


class Sessions:
    def __init__(self):
        self.items: OrderedDict[str, Workspace] = OrderedDict()
        self.lock = threading.Lock()

    def get(self, key: str) -> Workspace:
        with self.lock:
            if key not in self.items:
                self.items[key] = Workspace()
                while len(self.items) > MAX_SESSIONS:
                    self.items.popitem(last=False)
            self.items.move_to_end(key)
            return self.items[key]
