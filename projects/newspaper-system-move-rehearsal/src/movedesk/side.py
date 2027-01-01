"""One side of the paper, old or new: a small HTTP server with its own copy of every table."""

import sqlite3
import time
import uuid

from aiohttp import web

from .estate import SYSTEMS

SCHEMA = """
create table readers (key text primary key, paid integer, seen real);
create table stories (key text primary key, title text);
create table ad_views (key text primary key, at real);
create table sent_mail (key text primary key, subject text);
"""
SAMPLE_READERS = [f"reader{n}@example.org" for n in range(1, 21)]


class Side:
    def __init__(self, name: str, session):
        self.name, self.session = name, session
        self.db = sqlite3.connect(":memory:")
        self.db.executescript(SCHEMA)
        self.db.executemany("insert into readers values (?, 1, 0)", [(r,) for r in SAMPLE_READERS])
        self.db.execute("insert into stories values ('lead', 'Bridge reopens on Monday')")
        self.synced: set[str] = set()  # tables whose writes go to both sides
        self.unsynced: dict[str, set[str]] = {}
        self.broken: set[str] = set()
        self.other: str = ""
        self.switch: str = ""

    def app(self) -> web.Application:
        app = web.Application()
        app.router.add_route("*", "/do/{system}", self.serve)
        app.router.add_get("/rows/{table}", self.rows)
        app.router.add_post("/sync/{table}", self.sync)
        return app

    async def call(self, system: str, **params) -> None:
        """A call to another system goes through the switch, so it reaches whichever side serves it now."""
        async with self.session.get(
            f"{self.switch}/{system}", params=params, headers={"X-From": self.name}
        ) as answer:
            if answer.status >= 500:
                raise web.HTTPServiceUnavailable(text=f"{system} did not answer")

    async def write(self, table: str, row: tuple) -> None:
        marks = ",".join("?" * len(row))
        self.db.execute(f"insert or replace into {table} values ({marks})", row)
        if table in self.synced:
            async with self.session.post(f"{self.other}/sync/{table}", json=[row]) as answer:
                answer.raise_for_status()
        else:
            self.unsynced.setdefault(table, set()).add(row[0])

    async def serve(self, request: web.Request) -> web.Response:
        system, reader = request.match_info["system"], request.query.get("reader", "")
        if system in self.broken:
            raise web.HTTPServiceUnavailable(text="the new copy is failing")
        for called in SYSTEMS[system].calls:
            # The front page asks sign-in about a reader who has long been paying.
            await self.call(called, **({"reader": SAMPLE_READERS[0]} if called == "signin" else {}))
        if system == "signin":
            found = self.db.execute("select paid from readers where key = ?", (reader,)).fetchone()
            if not found or not found[0]:
                return web.Response(status=402, text="paywall")
            await self.write("readers", (reader, 1, time.time()))
        elif system == "subscriptions" and reader:
            await self.write("readers", (reader, 1, 0.0))
        elif system == "ads":
            await self.write("ad_views", (uuid.uuid4().hex, time.time()))
        elif system == "editor":
            await self.write("stories", ("lead", "Bridge reopens on Monday"))
        elif system == "mail":
            await self.write("sent_mail", (uuid.uuid4().hex, "Welcome"))
        return web.Response(text="ok")

    async def rows(self, request: web.Request) -> web.Response:
        table = request.match_info["table"]
        keys = self.unsynced.pop(table, set()) if "changed" in request.query else None
        found = self.db.execute(f"select * from {table}").fetchall()
        return web.json_response([r for r in found if keys is None or r[0] in keys])

    async def sync(self, request: web.Request) -> web.Response:
        table, rows = request.match_info["table"], await request.json()
        verb = "insert or ignore" if "keep" in request.query else "insert or replace"
        for row in rows:
            self.db.execute(f"{verb} into {table} values ({','.join('?' * len(row))})", row)
        return web.Response(text="ok")
