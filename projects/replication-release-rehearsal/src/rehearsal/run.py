"""One rehearsal: real copies of both databases, the release, a morning's work, and a row by row comparison."""

import contextlib
import re
import time
from collections import Counter

import psycopg
from psycopg import sql

from . import cluster, sample
from .files import Endpoint, Mappings, Plan, Settings, read, untested
from .replicator import Event, Task
from .sqlguard import RELEASE, REPORTING, Refused, Statement, split
from .work import Work

ID = sql.Identifier
MAX_DATABASE = 30_000_000
SECONDS = 25
TOO_LARGE = "The release makes the databases too large or takes too long for this demo."


class Files:
    """The plan after reading. Raises Refused, with the file and the line, when something cannot be used."""

    def __init__(self, p: Plan):
        self.release = split(p.release, RELEASE, "release.sql")
        if not self.release:
            raise Refused("release.sql is empty. Write at least one statement.")
        self.mappings: Mappings = read(Mappings, p.mappings, "table-mappings.json")
        self.settings: Settings = read(Settings, p.settings, "task-settings.json")
        self.endpoint: Endpoint = read(Endpoint, p.endpoint, "endpoint-settings.json")
        self.source_fix = split(p.source_fix, RELEASE, "source-fix.sql")
        self.before = split(p.before_sql, REPORTING, "reporting-before.sql")
        self.after = split(p.after_sql, REPORTING, "reporting-after.sql")


def rehearse(p: Plan) -> dict:
    f = Files(p)
    old = Files(p.model_copy(update=sample.start() | {"release": p.release})) if p.mode == "after" else f
    started = time.monotonic()
    with (
        cluster.pair() as (src, rpt, slot),
        cluster.connect(src) as reader,
        cluster.connect(src, runner=True) as app,
        cluster.connect(rpt, runner=True) as target,
    ):
        task = Task(reader, target, slot, old.mappings, old.settings, old.endpoint)
        task.attach()
        steps: list[dict] = []
        errors: list[dict] = []
        empty: list[dict] = []

        def check() -> None:
            size = reader.execute("SELECT pg_database_size(%s) + pg_database_size(%s)", [src, rpt]).fetchone()[0]
            if size > MAX_DATABASE or time.monotonic() - started > SECONDS:
                raise Refused(TOO_LARGE)

        def script(statements: list[Statement], conn: psycopg.Connection, file: str) -> None:
            for s in statements:
                try:
                    conn.execute(s.sql)
                except psycopg.Error as e:
                    errors.append({"file": file, "line": s.line, "message": said(e)})
                    return

        if p.mode == "before":
            script(f.before, target, "reporting-before.sql")
        marks: list[tuple[int, int]] = []
        for s in f.release:
            try:
                n = app.execute(s.sql).rowcount
            except psycopg.Error as e:
                if (e.sqlstate or "").startswith(("53", "54", "58", "XX")) or app.closed:
                    raise Refused(TOO_LARGE) from None
                return {
                    "failed": {"n": s.n, "line": s.line, "message": said(e)},
                    "statements": [{"n": x.n, "line": x.line, "sql": x.sql} for x in f.release],
                }
            check()
            marks.append((s.n, reader.execute("SELECT coalesce(max(id), 0) FROM awsdms_ddl_audit").fetchone()[0]))
            steps.append({"n": s.n, "line": s.line, "sql": s.sql, "rows": max(n, 0)})
        work = Work(app)
        work.run()
        changes = task.drain()
        check()
        if p.mode == "after":
            task.mappings, task.settings, task.endpoint = f.mappings, f.settings, f.endpoint
            script(f.source_fix, app, "source-fix.sql")
            script(f.before, target, "reporting-before.sql")
            changes += task.drain()

        def during(name: str) -> None:
            for key, (title, _) in sample.REPORTS.items():
                with contextlib.suppress(psycopg.Error):
                    if not target.execute(sql.SQL("SELECT 1 FROM {} LIMIT 1").format(ID(key))).fetchone():
                        empty.append({"table": name, "report": title})

        for name in p.reload:
            why = task.reload(name, lambda name=name: during(name))
            if why:
                errors.append({"file": "Tables to reload", "line": None, "message": f"{name}: {why}"})
        script(f.after, target, "reporting-after.sql")
        if p.mode == "after":
            more = Work(app, 2)
            more.run()
            work.done += more.done
            changes += task.drain()
        check()

        tables = compare(reader, target)
        left = {t["name"] for t in tables}
        task.tables = {k: t for k, t in task.tables.items() if t.name in left}
        reports = [report(reader, target, k) for k in sample.REPORTS]
        found = findings(p, f, task, tables, marks, reader, target)
        wrong = [x for x in found if x["level"] == "wrong"]
        for s in steps:
            mine = [x["level"] for x in found if x["stmt"] == s["n"]]
            s["state"] = "wrong" if "wrong" in mine else "note" if mine else "ok"
        return {
            "failed": None,
            "mode": p.mode,
            "statements": steps,
            "findings": found,
            "tables": tables,
            "reports": reports,
            "errors": errors,
            "refused": work.refused,
            "empty": empty,
            "work": {
                "written": work.done["written"],
                "changed": work.done["changed"],
                "deleted": work.done["deleted"],
                "applied": changes,
            },
            "console": {
                "tables": [
                    {
                        "name": t.name,
                        "state": t.state,
                        "loaded": t.loaded,
                        "inserts": t.inserts,
                        "updates": t.updates,
                        "deletes": t.deletes,
                        "ddls": t.ddls,
                    }
                    for t in sorted(task.tables.values(), key=lambda t: t.name)
                ],
                "errored": sum(t.state == "Table error" for t in task.tables.values()),
                "log": task.log[-40:],
            },
            "seconds": round(time.monotonic() - started, 1),
            "untested": untested(p.settings),
            "queries": [r.pop("query") for r in reports if "query" in r],
            "ok": not wrong and not errors and all(r["state"] in ("same", "removed") for r in reports),
        }


def said(e: psycopg.Error) -> str:
    return (e.diag.message_primary or str(e)).strip()


def columns(c: psycopg.Connection, table: str) -> list[dict] | None:
    row = c.execute(
        "SELECT table_columns(oid) FROM pg_class WHERE relname = %s AND relkind = 'r' AND relnamespace = 'public'::regnamespace",
        [table],
    ).fetchone()
    return row[0] if row else None


def names(c: psycopg.Connection) -> list[str]:
    return [
        n
        for (n,) in c.execute(
            "SELECT relname FROM pg_class WHERE relkind = 'r' AND relnamespace ="
            " 'public'::regnamespace AND relname NOT LIKE 'awsdms%' ORDER BY oid"
        )
    ]


def compare(source: psycopg.Connection, target: psycopg.Connection) -> list[dict]:
    out = []
    here = names(source)
    for name in here:
        a_cols, b_cols = columns(source, name) or [], columns(target, name)
        key = source.execute("SELECT table_key(oid) FROM pg_class WHERE relname = %s AND relkind = 'r'", [name]).fetchone()[0]
        t = {
            "name": name,
            "source": 0,
            "reporting": 0,
            "missing": 0,
            "extra": 0,
            "columns": {},
            "absent": [],
            "examples": [],
            "there": b_cols is not None,
            "key": key,
        }
        out.append(t)
        t["source"] = source.execute(sql.SQL("SELECT count(*) FROM {}").format(ID(name))).fetchone()[0]
        if b_cols is None:
            t["same"] = False
            continue
        there = {c["name"] for c in b_cols}
        t["absent"] = [c["name"] for c in a_cols if c["name"] not in there]
        both = [c["name"] for c in a_cols if c["name"] in there]
        if not both:
            t["same"] = False
            continue
        q = sql.SQL("SELECT {} FROM {}").format(sql.SQL(", ").join(sql.SQL("{}::text").format(ID(c)) for c in both), ID(name))
        a, b = source.execute(q).fetchall(), target.execute(q).fetchall()
        t["reporting"] = len(b)
        if key and set(key) <= set(both):
            at = [both.index(k) for k in key]
            left, right = ({tuple(r[i] for i in at): r for r in rows} for rows in (a, b))
            for k, row in left.items():
                other = right.get(k)
                label = ", ".join(str(x) for x in k)
                if other is None:
                    t["missing"] += 1
                    example(t, label, "row", "is there", "is missing")
                    continue
                for col, x, y in zip(both, row, other, strict=True):
                    if x != y:
                        kind = "empty" if y is None else "cut" if x and len(y) > 200 and x.startswith(y) else "other"
                        t["columns"].setdefault(col, Counter())[kind] += 1
                        example(t, label, col, x, y)
            t["extra"] = len(right.keys() - left.keys())
            for k in list(right.keys() - left.keys())[:2]:
                example(t, ", ".join(map(str, k)), "row", "was deleted", "is still there")
        else:
            left, right = Counter(a), Counter(b)
            t["missing"], t["extra"] = (left - right).total(), (right - left).total()
            for rows, x, y in (
                ((left - right), "is there", "is missing"),
                ((right - left), "is not there", "is there"),
            ):
                for row in list(rows)[:3]:
                    example(t, " | ".join(str(v) for v in row)[:90], "row", x, y)
        t["same"] = not (t["missing"] or t["extra"] or t["columns"] or t["absent"])
    for name in names(target):
        if name not in here:
            n = target.execute(sql.SQL("SELECT count(*) FROM {}").format(ID(name))).fetchone()[0]
            out.append(
                {
                    "name": name,
                    "source": None,
                    "reporting": n,
                    "missing": 0,
                    "extra": n,
                    "columns": {},
                    "absent": [],
                    "examples": [],
                    "there": True,
                    "key": [],
                    "same": False,
                }
            )
    return out


def example(t: dict, key: str, column: str, a, b) -> None:
    if sum(e["column"] == column for e in t["examples"]) < 3:
        t["examples"].append({"key": key, "column": column, "source": short(a), "reporting": short(b)})


def short(v: str | None) -> str:
    if v is None:
        return "NULL"
    return v if len(v) <= 60 else f"{len(v.encode()):,} bytes, ends in “{v[-24:].strip()}”"


def report(source: psycopg.Connection, target: psycopg.Connection, key: str) -> dict:
    title, query = sample.REPORTS[key]
    out = {"key": key, "title": title, "rows": [], "state": "removed", "why": ""}
    row = target.execute("SELECT pg_get_viewdef(oid) FROM pg_class WHERE relname = %s AND relkind = 'v'", [key]).fetchone()
    if not row:
        return out
    b = dict(target.execute(sql.SQL("SELECT * FROM {}").format(ID(key))).fetchall())
    try:
        # The truth is the report's own query, asked of the source.
        a = dict(source.execute(row[0]).fetchall())
    except psycopg.Error as e:
        return out | {
            "state": "broken",
            "why": said(e),
            "rows": [{"name": k, "source": None, "reporting": num(v)} for k, v in b.items()],
        }
    except ValueError:
        return out | {"state": "broken", "why": "the report no longer has two columns"}
    rows = [{"name": k, "source": num(a.get(k)), "reporting": num(b.get(k))} for k in sorted(a.keys() | b.keys(), key=str)]
    own = None
    with contextlib.suppress(psycopg.Error):
        own = source.execute(query).fetchall()
    # The runbook asks this again on both sides. A view follows a renamed table, the text it was made from does not.
    ask = query if own is not None and dict(own) == a else " ".join(row[0].split()).rstrip(";")
    return out | {"state": "same" if a == b else "wrong", "rows": rows, "query": ask}


def num(v) -> float | str | None:
    return v if v is None or isinstance(v, str) else float(v)


def findings(
    p: Plan,
    f: Files,
    task: Task,
    tables: list[dict],
    marks: list[tuple[int, int]],
    source: psycopg.Connection,
    target: psycopg.Connection,
) -> list[dict]:
    out: list[dict] = []

    def stmt(audit: int) -> int | None:
        return next((n for n, last in marks if audit <= last), None) if audit else None

    def last(table: str, *kinds: str) -> Event | None:
        return next((e for e in reversed(task.events) if e.table == table and (not kinds or e.kind in kinds)), None)

    def name_of(raw: str) -> str:
        return target.execute("SELECT quote_ident(%s)", [raw]).fetchone()[0]

    def add(
        kind: str,
        table: str,
        column: str,
        audit: int,
        title: str,
        why: str,
        log: str = "",
        level: str = "wrong",
        seen: bool = False,
        fixes: list[dict] | None = None,
    ) -> None:
        t = by.get(table, {"examples": []})
        rows = [e for e in t["examples"] if not column or e["column"] == column]
        out.append(
            {
                "id": f"{kind}:{table}:{column}",
                "kind": kind,
                "table": table,
                "column": column,
                "stmt": stmt(audit),
                "title": title,
                "why": why,
                "log": log,
                "level": level,
                "seen": seen,
                "examples": rows[:3] if level == "wrong" else [],
                "fixes": fixes if fixes and re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]{0,62}", table) else [],
            }
        )

    after = p.mode == "after"
    by = {t["name"]: t for t in tables}
    hung = {}
    for e in task.events:
        if e.kind.startswith("suspended"):
            hung.setdefault(e.table, e)
    for name, e in hung.items():
        if name not in by:
            continue  # dropped by hand on both sides
        t = by[name]
        views = depends(target, name, e.column)
        what = e.kind.partition(":")[2]
        off = t["missing"] + t["extra"] + sum(sum(c.values()) for c in t["columns"].values())
        fixes = []
        if views and what in ("alter_type", "drop_column", "drop_table"):
            keep = what == "alter_type"
            label = f"Drop the view {' and '.join(views)} first" + (" and make it again after" if keep else "")
            again = after and columns(source, name) is not None
            before = [f"DROP VIEW {name_of(v)}" for v in views]
            if after:
                before += catch_up(task, source, target, name)
                label += ", catch up by hand" + (f" and reload {name}" if again else "")
            fixes.append(
                fix(
                    label,
                    before=before,
                    after=[f"CREATE VIEW {name_of(v)} AS\n{definition(target, v)}" for v in views]
                    if keep
                    else [
                        f"-- {v} reads {e.column or name}, which the release drops. Its owner has to write the new one"
                        for v in views
                    ],
                    reload=[name] if again else [],
                )
            )
        add(
            "suspended",
            name,
            "",
            e.audit,
            f"{name} stopped. {off} rows are out of date",
            f"The reporting database said: {e.error}. The task then left this table out and went on with the others.",
            e.log,
            seen=True,
            fixes=fixes,
        )
    for t in tables:
        name = t["name"]
        if t["same"] or name in hung:
            continue
        if not t["there"]:
            e = last(name, "not_selected")
            add(
                "not_selected",
                name,
                "",
                e.audit if e else 0,
                f"{name} never arrives. The source has {t['source']} rows",
                "No rule in the table mappings selects this table, so the task skips it without a word.",
                fixes=[
                    fix(
                        f"Add {name} to the table mappings" + (" and load it" if after else ""),
                        include=name,
                        reload=[name] if after else [],
                    )
                ],
            )
            continue
        if t["source"] is None:
            add(
                "left",
                name,
                "",
                0,
                f"{name} is gone from the source and still in reporting",
                "The task settings say that a dropped table stays in the reporting database.",
            )
            continue
        for col in t["absent"]:
            e = last(name, "altered")
            add(
                "no_column",
                name,
                col,
                e.audit if e else 0,
                f"{name}.{col} never arrives",
                "The task does not copy table changes, or a rule removes this column. New values in it are left out.",
            )
        lost = [e for e in task.events if e.table == name and e.kind == "no_key"]
        if lost:
            made = last(name, "create_table")
            n = Counter(e.column for e in lost)
            parts = [count(n[k], word) for k, word in (("UPDATE", "change"), ("DELETE", "delete")) if n[k]]
            add(
                "no_key",
                name,
                "",
                made.audit if made else 0,
                f"{name} loses {' and '.join(parts)}",
                "The table has no primary key. The log then does not say which row was changed, so the task ignores it.",
                lost[0].log,
                fixes=[
                    fix(
                        "Ask the app team for a primary key" + (", then reload" if after else ""),
                        key=None if after else name,
                        source=[f"ALTER TABLE {name_of(name)} ADD COLUMN {name}_id bigint"
                        " GENERATED ALWAYS AS IDENTITY PRIMARY KEY"]
                        if after
                        else [],
                        reload=[name] if after else [],
                    )
                ]
                if made or after
                else [],
            )
        moved = [e for e in task.events if e.table == name and e.kind == "key_changed"]
        if moved:
            add(
                "key_changed",
                name,
                "",
                moved[0].audit,
                f"{name} keeps the old key of {count(len(moved), 'row')}",
                "DMS does not carry a change of a primary key. The update matches no row in the reporting database.",
                moved[0].log,
                fixes=[fix(f"Reload {name}", reload=[name])],
            )
        bad = [e for e in task.events if e.table == name and e.kind == "row_error"]
        for col, kinds in t["columns"].items():
            c = next(c for c in columns(source, name) or [] if c["name"] == col)
            e = next((x for x in task.events if x.table == name and x.kind == "add_column" and x.column == col), None)
            if kinds["empty"] and e and (c["default"] or c["made"]):
                plain = c["default"] if c["default"] and "(" not in c["default"].split("::")[0] else None
                fixes = []
                if plain:
                    value = plain.split("::")[0]
                    text = value if value.startswith("'") else f"'{value}'"
                    fixes = [
                        fix(
                            f"Fill the old rows with {value}",
                            after=[
                                f"UPDATE {name_of(name)} SET {name_of(col)} = {text} WHERE {name_of(col)} IS NULL"
                            ],
                        )
                    ]
                fixes.append(fix(f"Reload {name}", reload=[name]))
                add(
                    "old_rows",
                    name,
                    col,
                    e.audit,
                    f"{name}.{col} is empty in {count(kinds['empty'], 'old row')}",
                    "The source fills old rows without writing them to its log. The task only sees rows that change later.",
                    fixes=fixes,
                )
            elif kinds["empty"] and not bad:
                add(
                    "drift",
                    name,
                    col,
                    0,
                    f"{name}.{col} is empty in {count(kinds['empty'], 'row')}",
                    "The value did not reach the reporting database.",
                    fixes=[fix(f"Reload {name}", reload=[name])],
                )
            if kinds["cut"]:
                logs = [e for e in task.events if e.table == name and e.kind == "cut" and e.column == col]
                e = last(name, "altered", "create_table")
                need = longest(logs)
                size = enough(logs)
                low = f.settings.TargetMetadata.LobMaxSize
                fixes = [
                    fix(
                        f"Raise LobMaxSize to {size} KB" + (f" and reload {name}" if after else ""),
                        lob=size,
                        reload=[name] if after else [],
                    )
                ]
                if after:
                    fixes.append(fix("Raise LobMaxSize only", lob=size))
                if low * 1024 >= need:
                    fixes = [fix(f"Reload {name}", reload=[name])]
                add(
                    "cut",
                    name,
                    col,
                    e.audit if e else 0,
                    f"{name}.{col} is cut in {count(kinds['cut'], 'row')}",
                    f"The new limit of {low} KB only helps new rows. These were cut before."
                    if low * 1024 >= need
                    else f"The task cuts long text at {low} KB (LobMaxSize) and writes only a warning to its log.",
                    logs[0].log if logs else "",
                    fixes=fixes,
                )
            if kinds["other"] and not lost:
                add(
                    "drift",
                    name,
                    col,
                    0,
                    f"{name}.{col} differs in {count(kinds['other'], 'row')}",
                    "The two databases hold different values.",
                    fixes=[fix(f"Reload {name}", reload=[name])],
                )
        if bad:
            e = last(name, "altered", "create_table")
            cuts = [x for x in task.events if x.table == name and x.kind == "cut"]
            short_of = enough(cuts) if cuts else 0
            add(
                "row_error",
                name,
                "",
                e.audit if e else 0,
                f"{name} refused {count(len(bad), 'row')}",
                f"The reporting database said: {bad[0].error}." + (" The task had cut the value before." if short_of else ""),
                bad[0].log,
                fixes=[
                    fix(
                        f"Raise LobMaxSize to {short_of} KB" + (f" and reload {name}" if after else ""),
                        lob=short_of,
                        reload=[name] if after else [],
                    )
                ]
                if short_of
                else [],
            )
        if (t["missing"] or t["extra"]) and not lost and not bad and not moved:
            add(
                "drift",
                name,
                "",
                0,
                f"{name} has {t['missing']} rows too few and {t['extra']} too many",
                "The rows were not copied.",
                fixes=[fix(f"Reload {name}", reload=[name])],
            )
    for t in tables:
        there = {c["name"]: c["type"] for c in columns(target, t["name"]) or []}
        for c in columns(source, t["name"]) or []:
            if c["type"] == "boolean" and there.get(c["name"], "").startswith("character"):
                e = next(
                    (e for e in task.events if e.table == t["name"] and e.column == c["name"]),
                    last(t["name"], "create_table"),
                )
                add(
                    "as_text",
                    t["name"],
                    c["name"],
                    e.audit if e else 0,
                    f"{t['name']}.{c['name']} arrives as text",
                    f"The task writes true and false as varchar(5). A report that says WHERE {c['name']} fails.",
                    level="note",
                    fixes=[
                        fix(
                            "Keep it a boolean",
                            boolean=True,
                            before=[
                                f"ALTER TABLE {name_of(t['name'])} ALTER COLUMN {name_of(c['name'])}"
                                f" TYPE boolean USING {name_of(c['name'])}::boolean"
                            ]
                            if after
                            else [],
                        )
                    ],
                )
    out.sort(key=lambda x: (x["stmt"] or 99, x["level"] == "note"))
    return out


def longest(cuts: list[Event]) -> int:
    return max((int(e.log.split("LOB of ")[1].split()[0]) for e in cuts), default=0)


def enough(cuts: list[Event]) -> int:
    """The LobMaxSize, in KB, that fits the longest value seen."""
    return next((s for s in (32, 64, 128, 256, 512, 1024) if s * 1024 >= longest(cuts)), 1024)


def count(n: int, word: str) -> str:
    return f"{n} {word}" + ("" if n == 1 else "s")


def fix(label: str, **patch) -> dict:
    return {"label": label, "patch": patch}


def definition(target: psycopg.Connection, view: str) -> str:
    text = target.execute("SELECT pg_get_viewdef(oid) FROM pg_class WHERE relname = %s", [view]).fetchone()[0]
    return text.strip().rstrip(";")


def depends(target: psycopg.Connection, table: str, column: str) -> list[str]:
    q = (
        "SELECT DISTINCT v.relname FROM pg_depend d JOIN pg_rewrite r ON r.oid = d.objid JOIN pg_class v ON v.oid = r.ev_class"
        " JOIN pg_class t ON t.oid = d.refobjid LEFT JOIN pg_attribute a ON a.attrelid = t.oid AND a.attnum = d.refobjsubid"
        " WHERE d.classid = 'pg_rewrite'::regclass AND t.relname = %s AND (%s = '' OR a.attname = %s) ORDER BY 1"
    )
    return [n for (n,) in target.execute(q, [table, column, column])]


def catch_up(task: Task, source: psycopg.Connection, target: psycopg.Connection, table: str) -> list[str]:
    """The table changes that a suspended table missed, as SQL for the reporting side."""
    want, have = columns(source, table), {c["name"]: c for c in columns(target, table) or []}
    if want is None:
        return [f'DROP TABLE "{table}"']
    out = []
    for c in want:
        if c["name"] not in have:
            out.append(f'ALTER TABLE "{table}" ADD COLUMN "{c["name"]}" {task.type(c)}')
        elif have[c["name"]]["type"] != task.type(c):
            out.append(f'ALTER TABLE "{table}" ALTER COLUMN "{c["name"]}" TYPE {task.type(c)}')
    gone = have.keys() - {c["name"] for c in want}
    return out + [f'ALTER TABLE "{table}" DROP COLUMN "{n}"' for n in sorted(gone)]
