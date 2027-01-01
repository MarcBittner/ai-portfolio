"""The public page. It only reads: a visitor's choices travel in the address, so visitors never meet."""

import sqlite3
from enum import IntEnum
from functools import lru_cache
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Query
from fastapi.staticfiles import StaticFiles

from .report import report
from .world import HORIZON


class Share(IntEnum):
    one = 1
    five = 5
    ten = 10
    half = 50


class Margin(IntEnum):
    one = 1
    two = 2
    three = 3
    five = 5
    ten = 10


def create_app(db_path) -> FastAPI:
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)

    @lru_cache(maxsize=1024)
    def answer(release: str, day: int, share: int, margin: int) -> dict:
        conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
        try:
            return report(conn, release, day, share, margin)
        finally:
            conn.close()

    @app.get("/health")
    def health():
        answer("android", 1, 10, 3)
        return {"ok": True}

    @app.get("/api/decision")
    def decision(release: Literal["android", "ios", "web"] = "android",
                 day: int = Query(8, ge=1, le=HORIZON), share: Share = Share.ten, margin: Margin = Margin.three):
        try:
            return answer(release, day, int(share), int(margin))
        except LookupError as error:
            raise HTTPException(422, str(error)) from error

    app.mount("/", StaticFiles(directory=Path(__file__).parent / "static", html=True))
    return app
