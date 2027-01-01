"""The client's policy system, made up: a small HTTP service with its own SQLite database.

It takes one entry twice as two, and now and then it saves an entry and answers too late.
"""

import json
import sqlite3
import threading
import time
from contextlib import closing
from pathlib import Path

import uvicorn
from fastapi import FastAPI
from pydantic import BaseModel

LATE_EVERY = 23
LATE_SECONDS = 0.9


class Entry(BaseModel):
    request_key: str = ""
    fields: dict


def create_app(path: Path) -> FastAPI:
    path.unlink(missing_ok=True)
    lock = threading.Lock()

    def connect():
        return sqlite3.connect(path, timeout=10)

    with closing(connect()) as db, db:
        db.executescript(
            "create table entry(id integer primary key, run text, request_key text);"
            "create table version(entry_id integer, fields text);"
            "create table run(name text primary key, writes integer);"
            "create index entry_key on entry(run, request_key);")

    def saved(db, run: str) -> bool:
        """Counts the write and says whether this answer is one of the late ones."""
        db.execute("insert into run values (?, 1) on conflict(name) do update set writes = writes + 1", (run,))
        return db.execute("select writes from run where name = ?", (run,)).fetchone()[0] % LATE_EVERY == 5

    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)

    @app.post("/runs/{run}/entries")
    def add(run: str, entry: Entry):
        with lock, closing(connect()) as db, db:
            key = db.execute("insert into entry(run, request_key) values (?, ?)", (run, entry.request_key)).lastrowid
            db.execute("insert into version values (?, ?)", (key, json.dumps(entry.fields)))
            late = saved(db, run)
        if late:
            time.sleep(LATE_SECONDS)
        return {"id": key}

    @app.put("/runs/{run}/entries/{entry_id}")
    def change(run: str, entry_id: int, entry: Entry):
        with lock, closing(connect()) as db, db:
            db.execute("insert into version select id, ? from entry where id = ? and run = ?",
                       (json.dumps(entry.fields), entry_id, run))
            late = saved(db, run)
        if late:
            time.sleep(LATE_SECONDS)
        return {"id": entry_id}

    @app.get("/runs/{run}/entries")
    def read(run: str, request_key: str):
        with closing(connect()) as db:
            rows = []
            for (key,) in db.execute("select id from entry where run = ? and request_key = ? order by id",
                                     (run, request_key)).fetchall():
                versions = [json.loads(v) for (v,) in db.execute(
                    "select fields from version where entry_id = ? order by rowid", (key,))]
                rows.append({"id": key, "fields": versions[-1], "versions": versions})
        return rows

    @app.get("/runs/{run}/totals")
    def totals(run: str):
        with closing(connect()) as db:
            entries, keys = db.execute(
                "select count(*), count(distinct request_key) from entry where run = ?", (run,)).fetchone()
        return {"entries": entries, "duplicates": entries - keys}

    @app.delete("/runs/{run}")
    def drop(run: str):
        with lock, closing(connect()) as db, db:
            db.execute("delete from version where entry_id in (select id from entry where run = ?)", (run,))
            db.execute("delete from entry where run = ?", (run,))
            db.execute("delete from run where name = ?", (run,))
        return {}

    return app


class Service:
    def __init__(self, server: uvicorn.Server, thread: threading.Thread):
        self.server, self.thread = server, thread
        port = server.servers[0].sockets[0].getsockname()[1]
        self.url = f"http://127.0.0.1:{port}"

    def stop(self) -> None:
        self.server.should_exit = True
        self.thread.join(timeout=5)


def serve(path: Path) -> Service:
    """Starts the service on its own port of the loopback address."""
    server = uvicorn.Server(uvicorn.Config(create_app(path), host="127.0.0.1", port=0, log_level="warning"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    deadline = time.monotonic() + 10
    while not server.started:
        if time.monotonic() > deadline or not thread.is_alive():
            raise RuntimeError("the client system did not start")
        time.sleep(0.01)
    return Service(server, thread)
