"""Runs one model on a private in-memory copy of the made-up warehouse and judges it."""

import math
import re
import sqlite3
import threading

from modeldesk import samples

MAX_STEPS = 6_000_000
WORK_BUDGET = 200_000
MAX_ROWS = 5_000
ALLOWED = {sqlite3.SQLITE_SELECT, sqlite3.SQLITE_READ, sqlite3.SQLITE_FUNCTION}
BANNED_FUNCTIONS = {"load_extension", "zeroblob", "randomblob", "printf", "format"}
LIMITS = [("SQLITE_LIMIT_LENGTH", 2_000), ("SQLITE_LIMIT_SQL_LENGTH", 4_000), ("SQLITE_LIMIT_COLUMN", 40),
          ("SQLITE_LIMIT_COMPOUND_SELECT", 8), ("SQLITE_LIMIT_EXPR_DEPTH", 40), ("SQLITE_LIMIT_ATTACHED", 0),
          ("SQLITE_LIMIT_LIKE_PATTERN_LENGTH", 80)]

RULES = [
    {"id": "naming", "area": "Modeling", "title": "Name says the layer: stg_, dim_, fct_ or rpt_", "on": True},
    {"id": "grain", "area": "Modeling", "title": "The key (grain) is declared", "on": True},
    {"id": "layering", "area": "Modeling", "title": "Only staging models read raw tables", "on": True},
    {"id": "star", "area": "Transformation", "title": "No SELECT *", "on": True},
    {"id": "dates", "area": "Transformation", "title": "No dates typed into the SQL", "on": True},
    {"id": "keytest", "area": "Testing", "title": "The key has unique and not_null tests", "on": True},
    {"id": "tests", "area": "Testing", "title": "Every declared test passes on the data", "on": True},
    {"id": "described", "area": "Documentation", "title": "The model has a description", "on": True},
    {"id": "columns", "area": "Documentation", "title": "Every output column is documented", "on": True},
    {"id": "refs", "area": "Testing", "title": "A market column is tested against dim_market", "on": False},
    {"id": "cents", "area": "Modeling", "title": "Money columns are whole cents, named _cents", "on": False},
    {"id": "work", "area": "Performance", "title": f"Runs within {WORK_BUDGET:,} database steps", "on": False},
]
DEFAULT_RULES = [r["id"] for r in RULES if r["on"]]


class Refused(ValueError):
    pass


def _build():
    db = sqlite3.connect(":memory:", check_same_thread=False)
    db.execute("PRAGMA hard_heap_limit=100000000")
    db.executescript(
        "CREATE TABLE raw_markets(market TEXT, region TEXT);"
        "CREATE TABLE raw_ad_spend(row_id INT, day TEXT, market TEXT, channel TEXT, cost_cents INT);"
        "CREATE TABLE raw_responses(response_id TEXT, day TEXT, market TEXT, answer TEXT);")
    spend, answers = samples.rows()
    db.executemany("INSERT INTO raw_markets VALUES(?,?)", samples.MARKETS)
    db.executemany("INSERT INTO raw_ad_spend VALUES(?,?,?,?,?)", spend)
    db.executemany("INSERT INTO raw_responses VALUES(?,?,?,?)", answers)
    for name, sql in samples.UPSTREAM:
        db.execute(f"CREATE VIEW {name} AS {sql}")
    db.commit()
    return db


_TEMPLATE = _build()
_LOCK = threading.Lock()
_SLOTS = threading.Semaphore(2)
VIEWS = {name for name, _ in samples.UPSTREAM}


def _clean(value):
    if isinstance(value, bytes):
        return "(binary)"
    if isinstance(value, float) and not math.isfinite(value):
        return str(value)
    return value


def strip_comments(sql):
    return re.sub(r"(?s)--[^\n]*|/\*.*?\*/", " ", sql)


def execute(sql):
    """Run one read-only SELECT. Returns columns, rows, steps, raw tables read directly, query plan."""
    sql = sql.strip().rstrip(";")
    if not re.match(r"(?i)(select|with)\b", strip_comments(sql).lstrip()):
        raise Refused("A model is one SELECT statement.")
    with _SLOTS:
        db = sqlite3.connect(":memory:")
        try:
            with _LOCK:
                _TEMPLATE.backup(db)
            db.execute("PRAGMA automatic_index=OFF")
            for name, value in LIMITS:
                db.setlimit(getattr(sqlite3, name), value)
            raw_reads, steps = set(), [0]

            def authorize(action, first, second, _db, source):
                if action not in ALLOWED:
                    return sqlite3.SQLITE_DENY
                if action == sqlite3.SQLITE_FUNCTION and str(second).lower() in BANNED_FUNCTIONS:
                    return sqlite3.SQLITE_DENY
                if action == sqlite3.SQLITE_READ and str(first).startswith("raw_") and source not in VIEWS:
                    raw_reads.add(first)
                return sqlite3.SQLITE_OK

            def tick():
                steps[0] += 100
                return steps[0] > MAX_STEPS

            db.set_authorizer(authorize)
            plan = [row[3] for row in db.execute("EXPLAIN QUERY PLAN " + sql)]
            db.set_progress_handler(tick, 100)
            cursor = db.execute(sql)
            columns = [d[0] for d in cursor.description]
            rows = cursor.fetchmany(MAX_ROWS + 1)
            if len(rows) > MAX_ROWS:
                raise Refused(f"The model returns more than {MAX_ROWS:,} rows.")
            return columns, [[_clean(v) for v in r] for r in rows], steps[0], sorted(raw_reads), plan
        except (sqlite3.Error, sqlite3.Warning, MemoryError, OverflowError, UnicodeError) as error:
            text = str(error)
            if "interrupted" in text:
                text = f"Stopped after {MAX_STEPS:,} database steps. The query does too much work."
            elif "not authorized" in text or "prohibited" in text:
                text = "Refused: a model may only read tables with one SELECT."
            raise Refused(text or "The database could not run it.") from None
        finally:
            db.close()


def parse_spec(text):
    spec = {"description": "", "key": [], "unique": [], "not_null": [], "accepted": {}, "ref": {}, "column": {}}
    for number, line in enumerate(text.splitlines(), 1):
        if not line.strip():
            continue
        head, colon, value = line.partition(":")
        head, value = head.strip(), value.strip()
        kind, dot, column = head.partition(".")
        items = [v.strip() for v in value.split(",") if v.strip()]
        if colon and head == "description":
            spec["description"] = value
        elif colon and head in ("key", "unique", "not_null"):
            spec[head] = items
        elif colon and dot and column and kind == "accepted":
            spec["accepted"][column] = items
        elif colon and dot and column and kind in ("ref", "column"):
            spec[kind][column] = value
        else:
            raise Refused(f"Spec line {number} is not understood: {line.strip()[:60]!r}")
    return spec


def run_tests(spec, columns, rows):
    results = []

    def add(test, bad, note):
        results.append({"test": test, "failing": bad, "passed": bad == 0, "note": note})

    def index(name, test):
        if name in columns:
            return columns.index(name)
        add(test, 1, f"the model has no column {name}")
        return None

    if spec["unique"]:
        test = "unique " + ", ".join(spec["unique"])
        at = [index(c, test) for c in spec["unique"]]
        if None not in at:
            keys = [tuple(r[i] for i in at) for r in rows]
            add(test, len(keys) - len(set(keys)), "repeated rows for the same key")
    for name in spec["not_null"]:
        i = index(name, f"not_null {name}")
        if i is not None:
            add(f"not_null {name}", sum(r[i] is None for r in rows), "empty values")
    for name, allowed in spec["accepted"].items():
        i = index(name, f"accepted {name}")
        if i is not None:
            add(f"accepted {name}", sum(str(r[i]) not in allowed for r in rows), "values outside the list")
    markets = {m for m, _ in samples.MARKETS}
    for name, target in spec["ref"].items():
        test = f"ref {name} to {target}"
        if target != "dim_market.market":
            add(test, 1, "the only reference here is dim_market.market")
            continue
        i = index(name, test)
        if i is not None:
            add(test, sum(r[i] not in markets for r in rows), "values with no row in dim_market")
    return results


def review(name, sql, spec_text, rules=None):
    rules = DEFAULT_RULES if rules is None else rules
    spec = parse_spec(spec_text)
    columns, rows, steps, raw_reads, plan = execute(sql)
    tests = run_tests(spec, columns, rows)
    code = strip_comments(sql)
    stars = re.search(r"(?i)(\bselect\s+(distinct\s+)?|,\s*)(\w+\.)?\*", re.sub(r"'[^']*'", "''", code))
    dates = re.findall(r"'(\d{4}-\d{2}-\d{2})", code)
    key = spec["key"]
    untested = [f"unique on {', '.join(key)}"] if sorted(spec["unique"]) != sorted(key) else []
    untested += [f"not_null on {c}" for c in key if c not in spec["not_null"]]
    failed = [t for t in tests if not t["passed"]]
    undocumented = [c for c in columns if not spec["column"].get(c)]
    money = [c for c in columns if re.search(r"(?i)spend|cost|cents|revenue|dollar", c)
             and not c.endswith("_id")]
    bad_money = [c for c in money if not c.endswith("_cents")
                 or any(isinstance(r[columns.index(c)], float) for r in rows)]
    problems = {
        "naming": "" if re.match(r"(stg|dim|fct|rpt)_[a-z0-9_]+$", name) else f"{name!r} names no layer",
        "grain": "" if key and all(k in columns for k in key)
        else "add a line 'key: ...' naming output columns",
        "layering": f"reads {', '.join(raw_reads)} directly; read the staging model"
        if raw_reads and not name.startswith(("stg_", "dim_")) else "",
        "star": "list the columns by name" if stars else "",
        "dates": f"{', '.join(dates)} is fixed in the code; it goes stale" if dates else "",
        "keytest": "add " + "; ".join(untested) if key and untested else ("no key to test" if not key else ""),
        "tests": "; ".join(f"{t['test']}: {t['failing']} {t['note']}" for t in failed) if failed
        else ("" if tests else "no tests are declared"),
        "described": "" if spec["description"] else "add a line 'description: ...'",
        "columns": "no text for " + ", ".join(undocumented) if undocumented else "",
        "refs": "add 'ref.market: dim_market.market'"
        if "market" in columns and name != "dim_market" and "market" not in spec["ref"] else "",
        "cents": "not whole cents: " + ", ".join(bad_money) if bad_money else "",
        "work": f"took about {steps:,} steps; look for SCAN inside a subquery in the plan"
        if steps > WORK_BUDGET else "",
    }
    checks = [{**r, "passed": not problems[r["id"]], "detail": problems[r["id"]]}
              for r in RULES if r["id"] in rules]
    return {"name": name, "checks": checks, "tests": tests, "steps": steps, "plan": plan,
            "columns": columns, "rows": rows[:8], "row_count": len(rows),
            "passed": sum(c["passed"] for c in checks)}


def rollout(rules):
    """Every sample model as it stands, judged against the chosen standards."""
    out = []
    for model in samples.MODELS:
        result = review(model["name"], model["sql"], model["spec"], rules)
        out.append({"name": model["name"],
                    "results": {c["id"]: c["passed"] for c in result["checks"]},
                    "todo": [f"{c['title']}: {c['detail']}" for c in result["checks"] if not c["passed"]]})
    return out
