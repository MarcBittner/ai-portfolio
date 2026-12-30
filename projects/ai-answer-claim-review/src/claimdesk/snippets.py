"""The code shown inside the made-up AI answers, faults included on purpose, and the probes run against it."""
import sqlite3


def add_tag(tag, tags=[]):  # noqa: B006
    tags.append(tag)
    return tags


def find_user(db, name):
    return db.execute(f"SELECT name FROM users WHERE name = '{name}'").fetchall()


def binary_search(items, target):
    lo, hi = 0, len(items) - 1
    while lo < hi:
        mid = (lo + hi) // 2
        if items[mid] < target:
            lo = mid + 1
        elif items[mid] > target:
            hi = mid - 1
        else:
            return mid
    return -1


def probe_add_tag():
    add_tag.__defaults__[0].clear()
    first = list(add_tag("urgent"))
    second = list(add_tag("billing"))
    add_tag.__defaults__[0].clear()
    return [f'add_tag("urgent")  -> {first}', f'add_tag("billing") -> {second}']


def _users():
    db = sqlite3.connect(":memory:")
    db.execute("CREATE TABLE users (name TEXT)")
    db.executemany("INSERT INTO users VALUES (?)", [("ana",), ("ben",), ("chi",)])
    return db


def probe_find_user():
    db = _users()
    try:
        return [f"find_user(db, {n!r}) -> {find_user(db, n)}" for n in ("ana", "x' OR '1'='1")]
    finally:
        db.close()


def probe_table_placeholder():
    db = _users()
    try:
        db.execute("SELECT * FROM ?", ("users",))
        return ["the query ran"]
    except sqlite3.OperationalError as e:
        return ['db.execute("SELECT * FROM ?", ("users",))', f"OperationalError: {e}"]
    finally:
        db.close()


def probe_binary_search():
    items = [2, 5, 8, 13, 21]
    return [f"binary_search({items}, {t}) -> {binary_search(items, t)}" for t in (8, 21, 2)]
