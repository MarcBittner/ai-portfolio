"""The event intake that the apps post to. It is a service of its own, not part of the public page."""

import sqlite3
import threading
from itertools import groupby
from typing import Literal

from fastapi import FastAPI
from pydantic import BaseModel, Field, model_validator

SCHEMA = """
CREATE TABLE IF NOT EXISTS events (
  world TEXT NOT NULL, id TEXT NOT NULL, user INTEGER NOT NULL, kind TEXT NOT NULL,
  day INTEGER NOT NULL, sent INTEGER NOT NULL, version TEXT NOT NULL, sub INTEGER, renews_on INTEGER,
  PRIMARY KEY (world, id)
) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS intake (
  world TEXT NOT NULL, day INTEGER NOT NULL, stored INTEGER NOT NULL, duplicates INTEGER NOT NULL,
  PRIMARY KEY (world, day)
);
"""


class Event(BaseModel):
    id: str = Field(min_length=1, max_length=40)
    user: int = Field(ge=0, le=10**12)
    kind: Literal["exposure", "app_start", "crash", "trial_start", "payment", "renewal", "cancel"]
    day: int = Field(ge=1, le=90)
    sent: int = Field(ge=1, le=90)
    version: Literal["new", "old"]
    sub: bool | None = None
    renews_on: int | None = Field(default=None, ge=1, le=400)

    @model_validator(mode="after")
    def in_order(self):
        if self.sent < self.day:
            raise ValueError("sent before it happened")
        if self.kind == "exposure" and self.sub is None:
            raise ValueError("an exposure says whether the user subscribes")
        return self


class Batch(BaseModel):
    release: Literal["android", "ios", "web"]
    share: Literal[1, 5, 10, 50]
    events: list[Event] = Field(max_length=5000)


def create_app(db_path) -> FastAPI:
    conn = sqlite3.connect(db_path, check_same_thread=False)
    conn.execute("PRAGMA synchronous=OFF")
    conn.executescript(SCHEMA)
    lock = threading.Lock()
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)

    @app.post("/events")
    def events(batch: Batch):
        world = f"{batch.release}:{batch.share}"
        stored = 0
        with lock, conn:
            for sent, group in groupby(sorted(batch.events, key=lambda e: e.sent), key=lambda e: e.sent):
                rows = [(world, e.id, e.user, e.kind, e.day, e.sent, e.version, e.sub, e.renews_on) for e in group]
                before = conn.total_changes
                conn.executemany("INSERT OR IGNORE INTO events VALUES (?,?,?,?,?,?,?,?,?)", rows)
                new = conn.total_changes - before
                stored += new
                conn.execute(
                    "INSERT INTO intake VALUES (?,?,?,?) ON CONFLICT DO UPDATE SET "
                    "stored = stored + excluded.stored, duplicates = duplicates + excluded.duplicates",
                    (world, sent, new, len(rows) - new),
                )
        return {"stored": stored, "duplicates": len(batch.events) - stored}

    return app
