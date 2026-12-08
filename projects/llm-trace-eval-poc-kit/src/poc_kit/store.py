"""Regression cases saved from failure clusters (SQLite)."""

from __future__ import annotations

import sqlite3
import threading
import time


class Store:
    def __init__(self, path: str):
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.lock = threading.Lock()
        self.db.execute(
            "CREATE TABLE IF NOT EXISTS regression_cases (trace_id TEXT PRIMARY KEY, system TEXT, slice TEXT,"
            " mode TEXT, question TEXT, expected TEXT, created REAL)")
        self.db.commit()

    def add(self, trace: dict, mode: str, expected: str) -> bool:
        with self.lock:
            cur = self.db.execute(
                "INSERT OR IGNORE INTO regression_cases VALUES (?,?,?,?,?,?,?)",
                (trace["trace_id"], trace["system"], trace["slice"], mode, trace["question"], expected, time.time()))
            self.db.commit()
            return cur.rowcount == 1

    def all(self) -> list[dict]:
        with self.lock:
            rows = self.db.execute(
                "SELECT trace_id, system, slice, mode, question, expected FROM regression_cases ORDER BY created"
            ).fetchall()
        keys = ["trace_id", "system", "slice", "mode", "question", "expected"]
        return [dict(zip(keys, r, strict=True)) for r in rows]
