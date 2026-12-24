"""Runs one reader's query on the warehouse copy, in a process of its own.

DuckDB's own memory limit does not cover long strings and lists, so one query could take the whole app down.
Here the operating system stops this process instead, and the app goes on.
"""

import os
import pickle
import sys
import threading

import duckdb

HEADROOM = 112 * 1024 * 1024
MAX_ANSWER = 6 * 1024 * 1024
CONFIG = {"memory_limit": "48MB", "threads": 1, "temp_directory": ""}


class Stop(Exception):
    """The reader can act on this message."""


def lock(con):
    con.execute("SET autoinstall_known_extensions = false; SET autoload_known_extensions = false")
    con.execute("SET enable_external_access = false; SET lock_configuration = true")


def repair(con, steps):
    """Replaces or removes rows in temporary tables, which hide the real ones for this query only."""
    for table in dict.fromkeys(s["table"] for s in steps):
        con.execute(f"CREATE TEMP TABLE {table} AS SELECT * FROM main.{table}")
    for s in steps:
        con.execute(f"DELETE FROM temp.{s['table']} WHERE list_contains(?::BIGINT[], {s['key']})", [s["keys"]])
        if s["rows"]:
            picks = ", ".join(f"unnest(?::{kind}[])" for kind in s["kinds"])
            con.execute(
                f"INSERT INTO temp.{s['table']} SELECT {picks}", [list(c) for c in zip(*s["rows"], strict=True)]
            )


def limit_memory():
    if not os.path.exists("/proc/self/statm"):
        return
    import resource

    with open("/proc/self/statm") as f:
        used = int(f.read().split()[0]) * resource.getpagesize()
    resource.setrlimit(resource.RLIMIT_AS, (used + HEADROOM, used + HEADROOM))


def answer(con, sql, params, seconds, max_rows):
    statements = con.extract_statements(sql)
    if len(statements) != 1 or statements[0].type != duckdb.StatementType.SELECT:
        raise Stop("Send one SELECT statement. Nothing else is run.")
    named = {p.upper(): p for p in statements[0].named_parameters}
    unknown = sorted(set(named) - set(params))
    if unknown:
        raise Stop(f"Unknown variable ${unknown[0]}. Use $PERIOD_START and $PERIOD_END.")
    timer = threading.Timer(seconds, con.interrupt)
    timer.daemon = True
    timer.start()
    con.execute(statements[0], {p: params[u] for u, p in named.items()})
    names, rows, size = [d[0] for d in con.description], [], 0
    while len(rows) <= max_rows and (part := con.fetchmany(500)):
        size += len(pickle.dumps(part))
        if size > MAX_ANSWER:
            raise Stop("The query returns too much data. Return fewer or shorter columns.")
        rows += part
    timer.cancel()
    if len(rows) > max_rows:
        raise Stop(f"The query returns more than {max_rows:,} rows. A month has a few hundred discharges.")
    return names, rows


def main():
    job = pickle.load(sys.stdin.buffer)
    con = duckdb.connect(job["path"], read_only=True, config=CONFIG)
    repair(con, job["steps"])
    lock(con)
    limit_memory()
    try:
        reply = ("rows", answer(con, job["sql"], job["params"], job["seconds"], job["max_rows"]))
    except Stop as e:
        reply = ("refused", str(e))
    except duckdb.InterruptException:
        reply = ("slow", None)
    except (duckdb.OutOfMemoryException, MemoryError):
        reply = ("memory", None)
    except (duckdb.Error, RuntimeError) as e:
        reply = ("memory", None) if "bad_alloc" in str(e) else ("refused", f"The database could not run this SQL.\n{e}")
    sys.stdout.buffer.write(pickle.dumps(reply))
    sys.stdout.flush()
    os._exit(0)


if __name__ == "__main__":
    main()
