"""Runs a repair on a throwaway in-memory warehouse and compares every table with a clean build."""

import re
import threading
from contextlib import contextmanager
from datetime import date, datetime, time, timedelta

import duckdb

from backfill.plan import EVERY_ROW, Inputs, between, correction_name, downstream, make_plan, select_rows
from backfill.project import Model, Project
from backfill.schedule import loaded_through

MAX_DAYS = 400
WAIT_SECONDS = 25
_one_at_a_time = threading.Semaphore(1)

# Invented data. hash() makes every run the same.
SESSIONS = """
select 'S' || strftime(d, '%y%m%d') || lpad(n::varchar, 2, '0') as session_id,
       'P' || (hash(d, n, 'patch') % 900000 + 100000)::varchar as patch_id,
       'O' || strftime(d, '%y%m%d') || lpad(n::varchar, 2, '0') as order_id,
       'C' || lpad((hash(d, n, 'clinic') % 12 + 1)::varchar, 2, '0') as clinic_id,
       case when d >= date '{bad_from}' and hash(d, n, 'fw') % 100 < least(60, 8 + 3 * date_diff('day', date '{bad_from}', d))
            then '4.2' else '4.1' end as firmware,
       d as upload_date,
       (case when hash(d, n, 'short') % 100 < 7 then 6 + hash(d, n, 'hours') % 42
             else 60 + hash(d, n, 'hours') % 276 end)::decimal(10, 2) as worn_hours,
       (hash(d, n, 'gap') % 240)::integer as gap_minutes
from (select unnest(generate_series(date '{first}', date '{last}', interval 1 day))::date as d) days,
     (select unnest(range(1, 61)) as n) per_day
"""
ORDERS = """
select order_id, clinic_id,
       ['payer a', 'payer b', 'payer c', 'self-pay'][(hash(order_id, 'payer') % 4 + 1)::integer] as payer,
       (upload_date - (10 + (hash(order_id, 'date') % 15)::integer))::date as order_date
from pure_sessions
"""
CLINICS = """
select 'C' || lpad(n::varchar, 2, '0') as clinic_id, 'Clinic ' || n::varchar as clinic_name,
       ['North', 'South', 'West'][(n % 3 + 1)::integer] as region
from (select unnest(range(1, 13)) as n)
"""
FEEDS = {"wear_sessions": "upload_date", "orders": "order_date", "clinics": None}


class SandboxError(ValueError):
    pass


def _flat(message: str) -> str:
    return re.sub(r"\s+", " ", message.split("\n")[0])[:240]


class Warehouse:
    def __init__(self, project: Project, inputs: Inputs, through: date):
        self.project, self.inputs, self.through = project, inputs, through
        self.start_day = loaded_through(inputs.start, (inputs.night_from, inputs.night_to))
        self.feeds = {}
        for s in project.sources.values():
            feed = s.name.split(".")[-1]
            if feed not in FEEDS or len(s.path) != 3:
                raise SandboxError("The rehearsal only has the sample landing tables wear_sessions, orders and clinics. "
                                   f"This project also reads {s.name}. The plan above still holds.")
            self.feeds[feed] = s
        source = project.source(inputs.source)
        self.bad_feed = source.name.split(".")[-1]
        self.bad_day = FEEDS[self.bad_feed]
        if self.bad_day is None:
            raise SandboxError(f"The rehearsal cannot place a fault in {source.name}: that table has no dates. The plan above still holds.")
        if inputs.date_column.lower() != self.bad_day:
            raise SandboxError(f"The rehearsal dates {source.name} by {self.bad_day}. Set the date column to {self.bad_day}.")
        first = min(inputs.bad_from - timedelta(days=30), inputs.start.date() - timedelta(days=inputs.history_days))
        if (through - first).days > MAX_DAYS:
            raise SandboxError(f"The rehearsal covers at most {MAX_DAYS} days.")
        self.first = first
        self.models = [m for m in project.models.values() if m.sql]
        self.number = {m.uid: f"t{i}" for i, m in enumerate(self.models)}
        self.con = duckdb.connect(config={"threads": 1, "memory_limit": "96MB", "temp_directory": "", "allow_unsigned_extensions": False})
        self._open()

    # --- set-up --------------------------------------------------------------------------

    def _open(self) -> None:
        paths = [e.path for e in [*self.models, *self.feeds.values()]]
        for m in self.models:
            if len(m.path) != 3:
                raise SandboxError(f"{m.name}: the rehearsal needs database.schema.table names.")
        for db in {p[0] for p in paths}:
            if db in ("memory", "system", "temp"):
                raise SandboxError(f"The rehearsal cannot use a database called {db}.")
            self.con.execute(f"attach ':memory:' as \"{db}\"")
        for db, schema in {p[:2] for p in paths}:
            self.con.execute(f'create schema if not exists "{db}"."{schema}"')
        self.con.execute("create schema truth; create schema base; create schema work")
        self.con.execute("set enable_external_access = false; set lock_configuration = true")
        dates = {"bad_from": self.inputs.bad_from, "first": self.first, "last": self.through}
        self.con.execute(f"create table pure_sessions as {SESSIONS.format(**dates)}")
        self.con.execute(f"create table pure_orders as {ORDERS}; create table pure_clinics as {CLINICS}")
        self._make_fault()

    def _make_fault(self) -> None:
        column, day = self.inputs.column.lower(), self.bad_day
        window = f"{day} between date '{self.inputs.bad_from}' and date '{self.inputs.bad_to}'"
        feed = "sessions" if self.bad_feed == "wear_sessions" else self.bad_feed
        hit = "firmware = '4.2'" if feed == "sessions" else "hash(order_id, 'hit') % 3 = 0"
        if column == EVERY_ROW:
            self.con.execute(f"create table bad_{feed} as select * from pure_{feed} union all "
                             f"select * from pure_{feed} where {window} and {hit}")
            return
        kinds = dict(self.con.execute(f"select column_name, data_type from duckdb_columns() where table_name = 'pure_{feed}'").fetchall())
        if column not in kinds:
            raise SandboxError(f"The sample table {self.bad_feed} has no column {self.inputs.column}.")
        kind = kinds[column]
        wrong = "'UNKNOWN'" if kind == "VARCHAR" else f"{column} + 1" if kind == "DATE" else f"({column} / 24)::{kind}"
        self.con.execute(f"create table bad_{feed} as select * replace (case when {window} and {hit} then {wrong} "
                         f"else {column} end as {column}) from pure_{feed}")

    def _land(self, bad: bool, last: date, purge_on: date | None) -> None:
        for feed, source in self.feeds.items():
            name = "sessions" if feed == "wear_sessions" else feed
            table = f"bad_{name}" if bad and feed == self.bad_feed else f"pure_{name}"
            where = []
            if FEEDS[feed]:
                where.append(f"{FEEDS[feed]} <= date '{last}'")
                keep = self.inputs.keep_days if feed == self.bad_feed else source.keep_days
                if purge_on and keep:
                    where.append(f"{FEEDS[feed]} >= date '{purge_on - timedelta(days=keep)}'")
            condition = f" where {' and '.join(where)}" if where else ""
            self.con.execute(f"create or replace table {_name(source.path)} as select * from {table}{condition}")

    def _run(self, model: Model, sql: str) -> None:
        try:
            self.con.execute(sql)
        except duckdb.InterruptException:
            raise
        except duckdb.Error as e:
            raise SandboxError(f"{model.name} does not run in the rehearsal: {_flat(str(e))}") from None

    def _build(self, keep_as: str | None) -> None:
        for m in self.models:
            if m.kind == "view":
                self._run(m, f"create or replace view {_name(m.path)} as {m.sql}")
                continue
            self._run(m, f"create or replace table {_name(m.path)} as {m.sql if m.kind == 'table' else select_rows(m)}")
            if keep_as:
                self.con.execute(f"create or replace table {keep_as}.{self.number[m.uid]} as from {_name(m.path)}")

    def prepare(self) -> None:
        self._land(bad=False, last=self.through, purge_on=None)
        self._build("truth")
        self._land(bad=True, last=self.start_day, purge_on=None)
        self._build("base")
        self.reset()

    def reset(self) -> None:
        for m in self.models:
            if m.kind != "view":
                self.con.execute(f"create or replace table {_name(m.path)} as from base.{self.number[m.uid]}")
        self._land(bad=False, last=self.start_day, purge_on=self.inputs.start.date())

    # --- loads ---------------------------------------------------------------------------

    def _upsert(self, m: Model, rows: str) -> None:
        self._run(m, f"create or replace table work.fresh as {rows}")
        target = _name(m.path)
        if m.strategy != "append":
            if m.keys:
                match = " and ".join(f"old.{k} is not distinct from fresh.{k}" for k in m.keys)
                self._run(m, f"delete from {target} as old using work.fresh as fresh where {match}")
            elif m.day:
                self._run(m, f"delete from {target} where {m.day} in (select {m.day} from work.fresh)")
        self._run(m, f"insert into {target} from work.fresh")

    def nightly(self, day: date) -> None:
        self._land(bad=False, last=day, purge_on=day + timedelta(days=1))
        for m in self.models:
            if m.kind == "view":
                continue
            if m.kind == "incremental" and m.day:
                self._upsert(m, select_rows(m, f"\nwhere {m.day} = (select max({m.day}) from ({m.sql}\n) as newest)"))
            else:
                self._run(m, f"create or replace table {_name(m.path)} as {m.sql if m.kind == 'table' else select_rows(m)}")

    def run_step(self, step: dict, statements: list[str]) -> None:
        for sql in statements:
            self._run(self.project.models[step["id"]], sql)

    # --- comparison ----------------------------------------------------------------------

    def compare(self, m: Model, still_wrong=None, first_bad: date | None = None) -> dict:
        now, true = _name(m.path), f"truth.{self.number[m.uid]}"
        kinds = self.con.execute(f"select column_name, column_type from (describe {true})").fetchall()
        cols = [c for c, _ in kinds]
        # Averages of the same rows can differ in the last digit when they are added in another order.
        rounded = ", ".join(f"round({c}, 6) as {c}" if kind in ("DOUBLE", "FLOAT") else c for c, kind in kinds)
        keys = m.keys or cols
        k, day = ", ".join(keys), m.day if m.day in cols else None
        same = " and ".join(f"a.{c} is not distinct from b.{c}" for c in keys)
        first = first_bad or self.inputs.bad_from
        self.con.execute(f"""create or replace table work.diff as
            select distinct {k}, {day or 'null::date'} as at_day from (
              (select {rounded} from {now} except select {rounded} from {true}) union all
              (select {rounded} from {true} except select {rounded} from {now})) as d""")
        count = "select count(distinct (" + ", ".join(f"a.{c}" for c in keys) + ")) from work.diff a"
        lost_rows = f"a.at_day < date '{first}' and not exists (select 1 from {now} b where {same})"
        wrong = self.con.execute(f"{count} where not coalesce({lost_rows}, false)").fetchone()[0]
        lost = self.con.execute(f"{count} where {lost_rows}").fetchone()[0]
        copies = [self.con.execute(f"select count(*) - count(distinct ({k})) from {t}").fetchone()[0] for t in (now, true)]
        out = {"model": m.name, "rows": self.con.execute(f"select count(*) from {true}").fetchone()[0], "wrong": wrong,
               "history_lost": lost, "duplicates": max(0, copies[0] - copies[1]), "example": None}
        if still_wrong is None:
            out["surprises"] = wrong + lost + out["duplicates"]
        elif still_wrong == "all" or not day:
            out["surprises"] = 0
        else:
            out["surprises"] = self.con.execute(
                f"{count} where a.at_day not between date '{still_wrong[0]}' and date '{still_wrong[1]}'").fetchone()[0] + out["duplicates"]
        if wrong:
            out["example"] = self._example(m, now, true, cols, keys, same, lost_rows)
        return out

    def _example(self, m, now, true, cols, keys, same, lost_rows) -> dict | None:
        row = self.con.execute(f"""select a.* from work.diff a where not coalesce({lost_rows}, false)
                                   order by a.at_day desc nulls last, {', '.join(f'a.{c}' for c in keys)} limit 1""").fetchone()
        where = " and ".join(f"{c} is not distinct from ?" for c in keys)
        got = self.con.execute(f"select * from {now} where {where} limit 1", row[:len(keys)]).fetchone()
        want = self.con.execute(f"select * from {true} where {where} limit 1", row[:len(keys)]).fetchone()
        where_text = ", ".join(str(v) for v in row[:len(keys)])
        if got is None or want is None:
            return {"row": where_text, "now": "missing" if got is None else "is there", "should": "is there" if got is None else "no such row"}
        for c, a, b in zip(cols, got, want, strict=True):
            if a != b:
                return {"row": f"{where_text}: {c}"[:160], "now": str(a)[:160], "should": str(b)[:160]}
        return None

    def sent_changed(self, m: Model) -> int:
        now, base = _name(m.path), f"base.{self.number[m.uid]}"
        until = f" where {m.day} <= date '{self.start_day}'" if m.day else ""
        q = f"select (select count(*) from (from {base} except all from {now})) + " \
            f"(select count(*) from ((select * from {now}{until}) except all from {base}))"
        return self.con.execute(q).fetchone()[0]

    def correction_matches(self, m: Model, step: dict) -> bool:
        table, true = correction_name(m, self.inputs.start.date()), f"truth.{self.number[m.uid]}"
        conditions = []
        if step["day_from"]:
            conditions.append(f"{m.day} between date '{step['day_from']}' and date '{step['day_to']}'")
        if m.day:
            conditions.append(f"{m.day} <= (select max({m.day}) from {table})")
        if step["still_wrong"]:
            conditions.append(f"{m.day} not between date '{step['still_wrong'][0]}' and date '{step['still_wrong'][1]}'")
        where = " where " + " and ".join(conditions) if conditions else ""
        a, b = f"(select * from {table}{where})", f"(select * from {true}{where})"
        return self.con.execute(f"select (select count(*) from ({a} except all {b})) + (select count(*) from ({b} except all {a}))"
                                ).fetchone()[0] == 0


def _name(path: tuple[str, ...]) -> str:
    return ".".join(f'"{p}"' for p in path)


@contextmanager
def _warehouse(project: Project, inputs: Inputs, through: date, timeout: float):
    if not _one_at_a_time.acquire(timeout=WAIT_SECONDS):
        raise SandboxError("Other visitors are rehearsing right now. Try again in a moment.")
    w = timer = None
    try:
        w = Warehouse(project, inputs, through)
        timer = threading.Timer(timeout, w.con.interrupt)
        timer.start()
        w.prepare()
        yield w
    except duckdb.InterruptException:
        raise SandboxError(f"The rehearsal was stopped after {timeout:g} seconds. The SQL is too heavy for it.") from None
    except duckdb.Error as e:
        raise SandboxError(f"The rehearsal stopped: {_flat(str(e))}") from None
    finally:
        if timer:
            timer.cancel()
        if w:
            w.con.close()
        _one_at_a_time.release()


def _nights(inputs: Inputs, first_loaded: date, through: date) -> list[tuple[datetime, date]]:
    out, day = [], first_loaded + timedelta(days=1)
    while day <= through:
        out.append((datetime.combine(day + timedelta(days=1), time.fromisoformat(inputs.night_to)), day))
        day += timedelta(days=1)
    return out


def _timeline(plan: dict, inputs: Inputs, start_day: date, through: date) -> list[tuple]:
    events = [(at, 0, "night", day, None) for at, day in _nights(inputs, start_day, through)]
    for n, step in enumerate(plan["steps"]):
        parts = step["parts"] or ([{"start": step["start"]}] if step["sql"] else [])
        size = len(step["sql"]) // len(parts) if parts else 0
        for i, part in enumerate(parts):
            events.append((datetime.fromisoformat(part["start"]), 1, "job", n, step["sql"][i * size:(i + 1) * size]))
    return sorted(events, key=lambda e: (e[0], e[1], e[3] if e[2] == "job" else 0))


def _score(w: Warehouse, plan_name: str, plan: dict, title_steps: dict) -> dict:
    tables, sent = [], 0
    reached = {m.uid for m in downstream(w.project, w.project.source(w.inputs.source).uid)}
    for m in w.models:
        if m.kind == "view":
            continue
        if m.released:
            sent += w.sent_changed(m) if m.uid in reached else 0
            continue
        step = title_steps.get(m.uid)
        still = step["still_wrong"] if step and plan_name == "repair" else None
        first = date.fromisoformat(step["day_from"]) if step and step["day_from"] else None
        if step and step["still_wrong"] and step["still_wrong"] != "all":
            first = min(first or date.max, date.fromisoformat(step["still_wrong"][0]))
        tables.append(w.compare(m, still, first))
    return {
        "plan": plan_name, "tables": tables, "sent_changed": sent,
        **{k: sum(t[k] for t in tables) for k in ("wrong", "duplicates", "history_lost", "surprises")},
    }


def rehearse(project: Project, inputs: Inputs, timeout: float = 20) -> dict:
    plan = make_plan(project, inputs)
    if not plan["steps"]:
        raise SandboxError("There is nothing to rehearse: no table reads the bad column.")
    steps = {s["id"]: s for s in plan["steps"]}
    through = date.fromisoformat(plan["loaded_through"])
    results = []
    with _warehouse(project, inputs, through, timeout) as w:
        affected = [m for m in downstream(project, project.source(inputs.source).uid) if m.sql]
        nights = _nights(inputs, w.start_day, through)

        for m in affected:
            if m.kind == "table":
                w._run(m, f"create or replace table {_name(m.path)} as {m.sql}")
            elif m.kind == "incremental":
                w._upsert(m, select_rows(m, between(m, inputs.bad_from, inputs.bad_to) if m.day else ""))
        for _, day in nights:
            w.nightly(day)
        results.append(_score(w, "bad_days", plan, steps))

        w.reset()
        for m in affected:
            if m.kind in ("table", "incremental"):
                w._run(m, f"create or replace table {_name(m.path)} as {select_rows(m) if m.kind == 'incremental' else m.sql}")
        for _, day in nights:
            w.nightly(day)
        results.append(_score(w, "full_refresh", plan, steps))

        w.reset()
        for _, _, kind, what, statements in _timeline(plan, inputs, w.start_day, through):
            if kind == "night":
                w.nightly(what)
            else:
                w.run_step(plan["steps"][what], statements)
        repair = _score(w, "repair", plan, steps)
        corrected = [s for s in plan["steps"] if s["action"] == "correct" and s["still_wrong"] != "all"]
        repair["correction_matches"] = all(w.correction_matches(project.models[s["id"]], s) for s in corrected) if corrected else None
        results.append(repair)
    return {"results": results, "through": through.isoformat()}


def drill(project: Project, inputs: Inputs, stop_at: int, resume: bool, timeout: float = 20) -> dict:
    """Runs the plan, lets job number stop_at die between its delete and its insert, and optionally goes on from there."""
    plan = make_plan(project, inputs)
    jobs = [s for s in plan["steps"] if s["sql"]]
    if not 1 <= stop_at <= len(jobs):
        raise SandboxError(f"Pick a job from 1 to {len(jobs)}.")
    victim = plan["steps"].index(jobs[stop_at - 1])
    start_day = loaded_through(inputs.start, (inputs.night_from, inputs.night_to))
    final = date.fromisoformat(plan["loaded_through"])
    events = _timeline(plan, inputs, start_day, final)
    dies = next(i for i, e in enumerate(events) if e[2] == "job" and e[3] == victim)
    seen_nights = [e[3] for e in events[:dies] if e[2] == "night"]
    through = final if resume else max([start_day, *seen_nights])
    failed: dict = {}
    with _warehouse(project, inputs, through, timeout) as w:
        done = set()
        for i, (at, _, kind, what, statements) in enumerate(events):
            if i == dies:
                failed = _die(w, plan["steps"][what], statements) | {"at": at.isoformat(timespec="minutes")}
                if not resume:
                    break
            if kind == "night":
                w.nightly(what)
            else:
                w.run_step(plan["steps"][what], statements)
                if not any(e[2] == "job" and e[3] == what for e in events[i + 1:]):
                    done.add(plan["steps"][what]["id"])
        steps = {s["id"]: s for s in plan["steps"]}
        score = _score(w, "repair", plan, steps)
    products = []
    for p, planned in zip(project.products, plan["products"], strict=True):
        waiting = [s["model"] for s in jobs if s["id"] not in done and s["id"] in _above(project, p.inputs)]
        products.append({"label": p.label, "ship": not waiting and not planned["stays_wrong"], "waiting_for": waiting})
    return {"failed": failed, "resumed": resume, "done": [s["model"] for s in jobs if s["id"] in done], "products": products,
            "wrong": score["wrong"], "duplicates": score["duplicates"], "surprises": score["surprises"] if resume else None}


def _die(w: Warehouse, step: dict, statements: list[str]) -> dict:
    m = w.project.models[step["id"]]
    count = f"select count(*) from {_name(m.path)}"
    before = w.con.execute(count).fetchone()[0]
    deleted = 0
    w.con.execute("begin") if statements[0] != "begin" else None
    for sql in statements[:2] if statements[0] == "begin" else []:
        w._run(m, sql)
    deleted = before - w.con.execute(count).fetchone()[0]
    try:
        w.con.execute("select error('warehouse suspended by the resource monitor')")
    except duckdb.Error as e:
        reason = _flat(str(e)).removeprefix("Invalid Input Error: ")
    w.con.execute("rollback")
    return {"model": m.name, "id": m.uid, "reason": reason, "rows_before": before, "deleted_before_failure": deleted,
            "rows_after": w.con.execute(count).fetchone()[0]}


def _above(project: Project, uids: list[str]) -> set[str]:
    out, todo = set(), list(uids)
    while todo:
        uid = todo.pop()
        if uid in project.models and uid not in out:
            out.add(uid)
            todo.extend(project.models[uid].inputs)
    return out
