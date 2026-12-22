import random
import sqlite3

from . import data

COLUMNS = ["system", "op", "source_id", "changed_on", "full_name", "birth_date", "tax_last4", "email", "phone", "balance"]
MEMBER = "source_id text, changed_on text, full_name text, birth_date text, tax_last4 text, email text, phone text, balance real"

SCHEMA = f"""
create table change_log (seq integer primary key autoincrement, system text, op text, {MEMBER});
create table stg_change (seq integer primary key, system text, op text, {MEMBER});
create table source_record (system text, {MEMBER}, primary key (system, source_id));
create table golden (member_key text primary key, full_name text, birth_date text, tax_last4 text, email text, phone text,
                     balance real, sources text, records integer);
create table quarantine (id integer primary key autoincrement, seq integer unique, system text, source_id text, rule text,
                         field text, value text, owner text, open integer default 1);
create table watermark (system text primary key, seq integer);
create table run (id integer primary key autoincrement, status text);
create table activity (run_id integer, name text, status text, attempts integer, rows integer, note text, primary key (run_id, name));
create table day (n integer);
create table txn (id integer primary key, source_id text, posted_on text, amount real);
"""


def add_changes(con, rows):
    marks = ",".join("?" * len(COLUMNS))
    con.executemany(f"insert into change_log ({','.join(COLUMNS)}) values ({marks})", [[r[c] for c in COLUMNS] for r in rows])


def reset(con):
    for (name,) in con.execute("select name from sqlite_master where type='table' and name not like 'sqlite_%'").fetchall():
        con.execute(f"drop table {name}")
    con.executescript(SCHEMA)
    con.executemany("insert into watermark values (?, 0)", [("core",), ("bank",)])
    con.execute("insert into day values (1)")
    add_changes(con, data.day_one())
    r = random.Random(7)
    con.executemany(
        "insert into txn (source_id, posted_on, amount) values (?,?,?)",
        ((f"C-{r.randint(1, 4000):04d}", f"2026-{r.randint(1, 3):02d}-{r.randint(1, 28):02d}", r.randint(-900, 900)) for _ in range(120000)),
    )
    con.commit()


def connect(path=":memory:"):
    con = sqlite3.connect(path, check_same_thread=False)
    con.row_factory = sqlite3.Row
    reset(con)
    return con
