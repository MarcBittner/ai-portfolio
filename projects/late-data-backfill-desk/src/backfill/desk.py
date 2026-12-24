"""Plans, runs, proves and publishes a backfill in DuckDB."""

import datetime as dt
import itertools
import threading

import duckdb

from . import contract, data, models
from .contract import DeskError

DAYS = [str(data.FIRST + dt.timedelta(days=i)) for i in range(data.DAYS)]
WEEKS = DAYS[::7]
HABIT = DAYS[-data.HABIT_DAYS :]


class SimulatedCrash(Exception):
    def __init__(self, step: int, model: str, day: str):
        super().__init__(f"Stopped in step {step}, {model} for {day}.")


def partitions(model: str) -> list[str]:
    return WEEKS if model == "article_week" else DAYS


FULL_STEPS = sum(len(partitions(m)) for m in models.ORDER)


class Desk:
    """One DuckDB for the process. Every workspace is a database of its own inside it."""

    def __init__(self):
        self.con = duckdb.connect(":memory:", config={"memory_limit": "110MB", "threads": "1"})
        self.numbers = itertools.count(1)
        self.lock = threading.Lock()
        self.base = Workspace(self, "base")
        self.base.create()
        w = data.warehouse()
        self.base.seed(w["page_views"], w["signups"], w["ad_revenue"])

    def workspace(self, empty: bool = False) -> "Workspace":
        with self.lock:
            w = Workspace(self, f"ws{next(self.numbers)}")
            w.create(copy_of=None if empty else "base")
        return w


class Workspace:
    def __init__(self, desk: Desk, db: str):
        self.db = db
        self.con = desk.con.cursor()
        self.lock = threading.RLock()
        self.forget()

    def forget(self) -> None:
        self.current: dict | None = None
        self.started = False
        self.proof: dict | None = None

    def create(self, copy_of: str | None = None) -> None:
        q = self.con.execute
        q(f"attach ':memory:' as {self.db}")
        for schema in ("raw", "live", "stage", "habit", "truth"):
            q(f"create schema {self.db}.{schema}")
        if copy_of:
            for t in ("raw.page_views", "raw.signups", "raw.ad_revenue", *(f"live.{m}" for m in models.ORDER)):
                q(f"create table {self.db}.{t} as from {copy_of}.{t}")
            return
        q(f"""create table {self.db}.raw.page_views
              (event_id varchar, visitor_id varchar, article_id varchar, event_time timestamp)""")
        q(f"create table {self.db}.raw.signups (signup_id varchar, visitor_id varchar, signup_time timestamp)")
        q(f"create table {self.db}.raw.ad_revenue (network varchar, day date, revenue decimal(14, 2))")

    def close(self) -> None:
        with self.lock:
            self.con.execute(f"detach {self.db}")
            self.con.close()

    def seed(self, views, signups, revenue) -> None:
        self._insert("raw.page_views", views, 4)
        self._insert("raw.signups", signups, 3)
        self._insert("raw.ad_revenue", revenue, 3)
        self._full("live", "")

    def _insert(self, table: str, rows, width: int) -> None:
        rows = list(rows)
        if rows:
            columns = ", ".join(f"unnest(${i + 1})" for i in range(width))
            self.con.execute(f"insert into {self.db}.{table} select {columns}", [list(c) for c in zip(*rows)])

    def _full(self, schema: str, suffix: str) -> None:
        for m in models.ORDER:
            select = models.build(m, self.db, schema, suffix)
            self.con.execute(f"create or replace table {self.db}.{schema}.{m} as {select}")

    def rows(self, table: str, columns: str = "*", day: str | None = None) -> list[tuple]:
        where = f"where day = date '{day}'" if day else ""
        found = self.con.execute(f"select {columns} from {self.db}.{table} {where} order by all").fetchall()
        return [tuple(str(c) if isinstance(c, dt.date) else c for c in r) for r in found]

    # -- plan ---------------------------------------------------------------------------------

    def plan(self, delivery: dict) -> dict:
        with self.lock:
            self.forget()
            usual: dict[str, list[float]] = {}
            for network, amount in self.con.execute(f"select network, revenue from {self.db}.raw.ad_revenue").fetchall():
                usual.setdefault(network, []).append(float(amount))
            rows, check = contract.read(delivery["kind"], delivery["csv"], delivery.get("unit", "usd"), usual)
            steps: list[dict] = []
            if not check["held"]:
                self._stage_rows(delivery["kind"], rows, check)
                steps = self._steps()
            self.current = {"check": check, "steps": steps}
            return self.current

    def _stage_rows(self, kind: str, rows: list[tuple], check: dict) -> None:
        """Writes the raw tables as they will be: a row with a known ID replaces the old one."""
        q, db = self.con.execute, self.db
        key = {"page_views": "event_id", "ad_revenue": "network, day"}
        for table, columns in key.items():
            q(f"create or replace table {db}.raw.arrived as from {db}.raw.{table} limit 0")
            if table == kind:
                self._insert("raw.arrived", rows, len(contract.COLUMNS[kind]))
                known, same = q(f"""select count(*), count(*) filter (a = t) from {db}.raw.arrived a
                                    join {db}.raw.{table} t using ({columns})""").fetchone()
                check["new"], check["changed"], check["known"] = len(rows) - known, known - same, same
            q(f"""create or replace table {db}.raw.{table}_next as
                  select t.* from {db}.raw.{table} t anti join {db}.raw.arrived a using ({columns})
                  union all from {db}.raw.arrived""")
        q(f"drop table {db}.raw.arrived")
        q(f"""create or replace table {db}.raw.changed as
              select -1 as sign, * from (from {db}.raw.page_views except from {db}.raw.page_views_next)
              union all select 1, * from (from {db}.raw.page_views_next except from {db}.raw.page_views)""")

    def _steps(self) -> list[dict]:
        """Finds the days whose rows differ, by building sessions and credits of the changed visitors only."""
        db = self.db
        now, then = f"{db}.raw.page_views", f"{db}.raw.page_views_next"
        who = f"select visitor_id from {db}.raw.changed"
        why: dict[str, dict[str, str]] = {m: {} for m in models.ORDER}

        def differ(old: str, new: str, example: str) -> list[tuple]:
            return self.con.execute(f"""
                with a as ({old}), b as ({new}), d as (
                  (from a except from b) union all (from b except from a))
                select cast(day as varchar), count(distinct visitor_id), min({example}) from d group by 1 order by 1
                """).fetchall()

        for day, n, example in differ(models.sessions(now, who), models.sessions(then, who), "visitor_id"):
            why["sessions"][day] = f"Sessions of {_many(n, 'visitor')} start, end or count differently. One is {example}."
        signups = f"{db}.raw.signups"
        old, new = models.signup_credit(now, signups, who), models.signup_credit(then, signups, who)
        for day, n, example in differ(old, new, "signup_id"):
            why["signup_credit"][day] = (
                f"{_many(n, 'signup')} get{'s' if n == 1 else ''} credit for another article: "
                f"a read in the 7 days before has changed. One is {example}."
            )
        for day, n in self.con.execute(f"""
                select cast(cast(event_time as date) as varchar), sum(abs(s)) from (
                  select date_trunc('day', event_time) as event_time, article_id, sum(sign) as s
                  from {db}.raw.changed group by all having s <> 0) group by 1""").fetchall():
            text = f"{_many(int(n), 'view')} more or less, so each network's revenue is split anew over the articles."
            why["ad_revenue"][day] = text
            why["article_day"][day] = f"{_many(int(n), 'view')} more or less."
        for day, name, a, b in self.con.execute(f"""
                select cast(day as varchar), network, o.revenue, n.revenue from {db}.raw.ad_revenue_next n
                left join {db}.raw.ad_revenue o using (network, day) where o.revenue is distinct from n.revenue
                order by 1, 2""").fetchall():
            before = "nothing" if a is None else f"${a:,}"
            why["ad_revenue"][day] = f"{name} reports ${b:,}. It was {before}."
        for upstream in models.ORDER[:3]:
            for day in why[upstream]:
                why["article_day"].setdefault(day, f"It adds up {upstream} of this day.")
        for day in sorted(why["article_day"]):
            week = models.week_of(day)
            why["article_week"].setdefault(week, "It adds up article_day of this week.")
        return [{"model": m, "day": d, "why": why[m][d]} for m in models.ORDER for d in sorted(why[m])]

    # -- run ----------------------------------------------------------------------------------

    def _ready(self) -> dict:
        if not self.current:
            raise DeskError("Plan the rebuild first.")
        if self.current["check"]["held"]:
            raise DeskError("The file is held. Nothing is rebuilt from it.")
        return self.current

    def done(self) -> list[tuple]:
        return self.rows("stage.ledger", "model, day") if self.started else []

    def run(self, crash_at: int | None = None) -> dict:
        """Builds the planned days in a copy. A step and its line in the ledger are one transaction."""
        with self.lock:
            steps = self._ready()["steps"]
            self.proof = None
            if not self.started:
                self._copy_live("stage")
                self.con.execute(f"create or replace table {self.db}.stage.ledger (model varchar, day date)")
                self.started = True
            finished = set(self.done())
            ran = 0
            for i, s in enumerate(steps, 1):
                if (s["model"], s["day"]) in finished:
                    continue
                self.con.execute("begin")
                try:
                    self._rebuild("stage", s["model"], s["day"])
                    if i == crash_at:
                        raise SimulatedCrash(i, s["model"], s["day"])
                    self.con.execute(f"insert into {self.db}.stage.ledger values (?, ?)", [s["model"], s["day"]])
                    self.con.execute("commit")
                except BaseException:
                    self.con.execute("rollback")
                    raise
                ran += 1
            return {"ran": ran, "skipped": len(finished)}

    def _copy_live(self, schema: str) -> None:
        for m in models.ORDER:
            self.con.execute(f"create or replace table {self.db}.{schema}.{m} as from {self.db}.live.{m}")

    def _rebuild(self, schema: str, model: str, day: str) -> None:
        self.con.execute(f"delete from {self.db}.{schema}.{model} where day = date '{day}'")
        self.con.execute(f"insert into {self.db}.{schema}.{model} {models.build(model, self.db, schema, '_next', day)}")

    # -- prove and publish --------------------------------------------------------------------

    def prove(self) -> dict:
        """Compares the staged tables, and what the usual habit would give, with a full rebuild."""
        with self.lock:
            steps = self._ready()["steps"]
            if len(self.done()) < len(steps):
                raise DeskError("Run all steps first.")
            if not self.started:
                self._copy_live("stage")
            self._full("truth", "_next")
            self._copy_live("habit")
            habit = 0
            for m in models.ORDER:
                for day in sorted({models.week_of(d) for d in HABIT}) if m == "article_week" else HABIT:
                    self._rebuild("habit", m, day)
                    habit += 1
            staged, usual = self._wrong("stage"), self._wrong("habit")
            gap = self.con.execute(f"""select (select coalesce(sum(revenue), 0) from {self.db}.raw.ad_revenue_next)
                - (select coalesce(sum(ad_revenue), 0) from {self.db}.stage.article_week)""").fetchone()[0]
            self.proof = {
                "plan": {"steps": len(steps), **staged},
                "habit": {"steps": habit, **usual},
                "full": {"steps": FULL_STEPS},
                "revenue_gap": round(abs(float(gap)), 2),
                "changes": self._changes(),
            }
            return self.proof

    def _wrong(self, schema: str) -> dict:
        found = []
        for m in models.ORDER:
            keys = " and ".join(f"t.{k} = x.{k}" for k in models.KEYS[m])
            found += [
                {"model": m, "day": day, "rows": n}
                for day, n in self.con.execute(f"""
                    select cast(coalesce(t.day, x.day) as varchar), count(*)
                    from {self.db}.truth.{m} t full join {self.db}.{schema}.{m} x on {keys}
                    where t is distinct from x group by 1 order by 1""").fetchall()
            ]
        return {"wrong_rows": sum(f["rows"] for f in found), "wrong_days": found}

    def _changes(self) -> dict:
        db = self.db
        total = """select day, sum(views) as views, sum(sessions) as sessions, sum(ad_revenue) as revenue,
          coalesce(sum(signups) filter (article_id <> '-'), 0) as credited"""
        weeks = self.con.execute(f"""
            with old as ({total} from {db}.live.article_week group by day),
              new as ({total} from {db}.stage.article_week group by day)
            select cast(day as varchar), o.views, n.views, o.sessions, n.sessions, o.revenue, n.revenue, o.credited, n.credited
            from old o full join new n using (day) where o is distinct from n order by 1""").fetchall()
        articles = self.con.execute(f"""
            select cast(coalesce(l.day, s.day) as varchar), coalesce(l.article_id, s.article_id) as article,
              coalesce(l.views, 0), coalesce(s.views, 0), coalesce(l.ad_revenue, 0), coalesce(s.ad_revenue, 0),
              coalesce(l.signups, 0), coalesce(s.signups, 0)
            from {db}.live.article_week l full join {db}.stage.article_week s using (day, article_id)
            where l is distinct from s
            order by abs(coalesce(s.signups, 0) - coalesce(l.signups, 0)) desc,
              abs(coalesce(s.ad_revenue, 0) - coalesce(l.ad_revenue, 0)) desc, 1, 2 limit 8""").fetchall()
        titles = {a: t for a, _, t in data.articles()}
        return {
            "weeks": [
                {"week": w[0], **{k: [float(w[i] or 0), float(w[i + 1] or 0)] for k, i in
                                  (("views", 1), ("sessions", 3), ("ad_revenue", 5), ("signups", 7))}}
                for w in weeks
            ],
            "articles": [
                {"week": a[0], "title": titles.get(a[1], "Without an article"), "views": [a[2], a[3]],
                 "ad_revenue": [float(a[4]), float(a[5])], "signups": [a[6], a[7]]}
                for a in articles
            ],
        }

    def publish(self) -> dict:
        """Moves the planned days and the raw rows into the live tables in one transaction."""
        with self.lock:
            steps = self._ready()["steps"]
            if not self.proof:
                raise DeskError("Compare with a full rebuild before you publish.")
            if self.proof["plan"]["wrong_rows"]:
                raise DeskError("The rebuilt days differ from a full rebuild. Nothing is published.")
            q, db = self.con.execute, self.db
            q("begin")
            try:
                for s in steps:
                    q(f"delete from {db}.live.{s['model']} where day = date '{s['day']}'")
                    q(f"insert into {db}.live.{s['model']} from {db}.stage.{s['model']} where day = date '{s['day']}'")
                for table in ("page_views", "ad_revenue"):
                    q(f"delete from {db}.raw.{table}")
                    q(f"insert into {db}.raw.{table} from {db}.raw.{table}_next")
                q("commit")
            except BaseException:
                q("rollback")
                raise
            self.forget()
            return {"published": len(steps)}


def _many(n: int, word: str) -> str:
    return f"{n:,} {word}" + ("" if n == 1 else "s")
