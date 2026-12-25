"""Deterministic answer checkers, one per check type."""
import json
import re
import sqlite3

ORDERS = [
    (1, "Acme Medical", "open", 120.0, "2026-09-03"), (2, "Acme Medical", "open", 480.0, "2026-09-10"),
    (3, "Acme Medical", "open", 75.0, "2026-10-01"), (4, "Birch Supply", "cancelled", 900.0, "2026-09-12"),
    (5, "Birch Supply", "open", 60.0, "2026-10-04"), (6, "Cedar Labs", "shipped", 310.0, "2026-10-09"),
    (7, "Cedar Labs", "open", 45.0, "2026-10-20"), (8, "Dune Health", "cancelled", 15.0, "2026-10-21"),
]


def unfence(text: str) -> str:
    m = re.search(r"```[a-zA-Z]*\n(.*?)```", text, re.S)
    return (m.group(1) if m else text).strip()


def _rows(query: str):
    db = sqlite3.connect(":memory:")
    db.execute("create table orders(id integer, vendor text, status text, total real, created text)")
    db.executemany("insert into orders values (?,?,?,?,?)", ORDERS)
    db.set_authorizer(lambda action, *_: sqlite3.SQLITE_OK if action in (sqlite3.SQLITE_SELECT, sqlite3.SQLITE_READ, sqlite3.SQLITE_FUNCTION) else sqlite3.SQLITE_DENY)
    ticks = [0]

    def stop() -> int:
        ticks[0] += 1
        return ticks[0] > 1000

    db.set_progress_handler(stop, 1000)
    return [tuple(round(v, 4) if isinstance(v, float) else v for v in r) for r in db.execute(query).fetchmany(50)]


def passed(check: dict, answer: str) -> bool:
    text = unfence(answer)
    kind = check["type"]
    try:
        if kind == "label":
            return text.strip().strip("\"'`*. ").lower() in check["ok"]
        if kind == "number":
            found = re.findall(r"-?\d[\d,]*(?:\.\d+)?", text)
            return bool(found) and float(found[-1].replace(",", "")) == check["value"]
        if kind == "json":
            return json.loads(text) == check["value"]
        if kind == "sql":
            return _rows(text.rstrip("; \n")) == _rows(check["answer"])
        if kind == "regex":
            pattern = text.strip("`").strip()
            if len(pattern) > 200:
                return False
            rx = re.compile(pattern)
            return all(rx.fullmatch(s) for s in check["yes"]) and not any(rx.fullmatch(s) for s in check["no"])
    except (ValueError, re.error, sqlite3.Error):
        return False
    raise ValueError(f"unknown check type {kind}")
