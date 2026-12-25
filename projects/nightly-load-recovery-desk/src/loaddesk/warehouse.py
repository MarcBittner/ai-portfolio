"""The sample night in a real DuckDB database. Each run builds its own copy in memory and throws it away."""

from datetime import datetime

import duckdb

from . import sample
from .inputs import parse_rows, parse_run, parse_runbook
from .planner import GUESS_MINUTES, lay_out, make_plan, upstream

DAY = "2026-03-17"

SOURCES = f"""
create schema erp; create schema crm; create schema wms; create schema files;
create schema raw; create schema stg; create schema mart; create schema outbox;

create table erp.order_lines as
with days(order_date, n) as (values (date '2026-03-13', 1987), (date '2026-03-16', 2046), (date '{DAY}', 2013))
select (day(order_date) * 10000 + i)::int as order_line_id, order_date,
  ['Public sector', 'Enterprise', 'Mid-market'][1 + (i * 7) % 3] as sales_team,
  (1 + (i * 31) % 6)::int as qty,
  (35 + (i * 7919) % 940 + ((i * 17) % 100) / 100)::decimal(12, 2) as unit_price,
  case when order_date < date '{DAY}' or i <= 412 then order_date + interval 23 hour
       else timestamp '2026-03-18 02:50' end as posted_at
from days, range(1, n + 1) as r(i);

create table files.cost_lines as
select ['fennimore.csv', 'quillan.csv', 'tarrow.csv'][1 + (order_line_id - 1) % 10000 % 3] as file,
  ((order_line_id - 1) % 10000 // 3 + 1)::int as line, order_line_id, order_date as load_date,
  (unit_price * (78 + order_line_id % 15) / 100)::decimal(12, 2)::varchar as unit_cost
from erp.order_lines;
update files.cost_lines set unit_cost = '{sample.BAD_LINE["text"]}'
where file = '{sample.BAD_LINE["file"]}' and line = {sample.BAD_LINE["line"]} and load_date = '{DAY}';
create table files.set_aside (file varchar, line int, load_date date);

create table wms.shipments as
select order_line_id, qty - (order_line_id % 7 = 0)::int as units, order_date as load_date from erp.order_lines
where (order_date = date '2026-03-13' and order_line_id % 10000 <= 1698)
   or (order_date = date '2026-03-16' and order_line_id % 10000 <= 1748)
   or (order_date = date '{DAY}' and order_line_id % 10000 <= 1721);

create table wms.stock as select i as item, (i * 37) % 180 as units from range(1, 241) r(i);
create table crm.accounts as select i as account_id, 'Account ' || i as name from range(1, 319) r(i);

create table raw.accounts (account_id int primary key, name varchar);
create table raw.order_lines (order_line_id int primary key, order_date date, sales_team varchar, qty int,
  unit_price decimal(12, 2));
create table raw.distributor_costs (order_line_id int, unit_cost decimal(12, 2), load_date date);
create table raw.shipments (order_line_id int, units int, load_date date);
create table raw.stock as select * from wms.stock where false;
create table outbox.booking_files (order_date date, lines int);
"""

SYNC_ORDERS = """insert or replace into raw.order_lines
select order_line_id, order_date, sales_team, qty, unit_price from erp.order_lines
where order_date = '{day}' and posted_at <= '{seen}'"""

LOAD_FILE = """insert into raw.distributor_costs
select order_line_id, unit_cost::decimal(12, 2), load_date from files.cost_lines c
where file = '{file}' and load_date = '{day}'
  and not exists (from files.set_aside s where s.file = c.file and s.line = c.line and s.load_date = c.load_date)"""

SQL = {
    "sync_crm_accounts": ["insert or replace into raw.accounts select * from crm.accounts"],
    "sync_erp_orders": [SYNC_ORDERS],
    "load_distributor_costs": [LOAD_FILE.replace("{file}", f"{f}.csv") for f in ("fennimore", "quillan", "tarrow")],
    "sync_warehouse_stock": ["create or replace table raw.stock as select * from wms.stock"],
    "load_shipments": ["insert into raw.shipments select * from wms.shipments where load_date = '{day}'"],
    "stg_orders": ["create or replace table stg.orders as select * from raw.order_lines where qty > 0"],
    "stg_costs": ["""create or replace table stg.costs as
select order_line_id, sum(unit_cost) as unit_cost from raw.distributor_costs group by order_line_id"""],
    "fct_order_margin": ["""create or replace table mart.order_margin as
select o.order_line_id, o.order_date, o.sales_team, o.qty * o.unit_price as revenue, o.qty * c.unit_cost as cost
from stg.orders o left join stg.costs c using (order_line_id)"""],
    "fct_open_backlog": ["""create or replace table mart.open_backlog as
select o.order_line_id, (o.qty - coalesce(s.units, 0)) * o.unit_price as open_value
from stg.orders o left join (select order_line_id, sum(units) as units from raw.shipments group by 1) s
  using (order_line_id)"""],
    "fct_stock_position": ["create or replace table mart.stock_position as select item, units from raw.stock"],
    "send_booking_file": ["""insert into outbox.booking_files
select order_date, count(*) from stg.orders where order_date = '{day}' group by 1"""],
}

MONEY, COUNT = "money", "count"
REPORTS = {
    "open_backlog_report": [("Open value", MONEY, "select sum(open_value) from mart.open_backlog", """
        select sum((o.qty - coalesce(s.units, 0)) * o.unit_price) from erp.order_lines o
        left join wms.shipments s using (order_line_id)""")],
    "shipments_report": [("Units shipped", COUNT,
                          f"select sum(units) from raw.shipments where load_date = '{DAY}'",
                          f"select sum(units) from wms.shipments where load_date = '{DAY}'")],
    "daily_margin_report": [
        ("Revenue", MONEY, f"select sum(revenue) from mart.order_margin where order_date = '{DAY}'",
         f"select sum(qty * unit_price) from erp.order_lines where order_date = '{DAY}'"),
        ("Cost", MONEY, f"select sum(cost) from mart.order_margin where order_date = '{DAY}'",
         f"""select sum(o.qty * try_cast(c.unit_cost as decimal(12, 2))) from erp.order_lines o
             join files.cost_lines c using (order_line_id) where o.order_date = '{DAY}'"""),
        ("Lines without cost", COUNT,
         f"""select nullif(count(*) filter (cost is null), count(*)) from mart.order_margin
             where order_date = '{DAY}'""",
         f"""select count(*) from files.cost_lines where load_date = '{DAY}'
             and try_cast(unit_cost as decimal(12, 2)) is null"""),
    ],
    "stock_report": [("Units on hand", COUNT, "select sum(units) from mart.stock_position",
                      "select sum(units) from wms.stock")],
}

STRATEGIES = {"nothing": "Nobody acts", "red": "Clear the red tasks", "all": "Rerun everything", "plan": "The plan"}


def _sql(task: str, seen: str = "2026-03-18 06:00", day: str = DAY) -> list[str]:
    return [s.replace("{day}", day).replace("{seen}", seen) for s in SQL[task]]


def _execute(con, statements: list[str]) -> int:
    rows = 0
    for s in statements:
        got = con.execute(s).fetchone()
        rows += got[0] if got and isinstance(got[0], int) else 0
    return rows


def build_night():
    """Two good loads, then last night as it happened, by running the same SQL as the recovery."""
    con = duckdb.connect(":memory:", config={"threads": 1, "memory_limit": "64MB"})
    con.execute(SOURCES)
    for day in ("2026-03-13", "2026-03-16"):
        for task in SQL:
            if task != "send_booking_file":
                _execute(con, _sql(task, day=day))
    for task in ("sync_crm_accounts", "sync_erp_orders", "load_shipments"):
        _execute(con, _sql(task, seen="2026-03-18 02:05"))
    first_file, second_file, _ = _sql("load_distributor_costs")
    _execute(con, [first_file])
    try:
        _execute(con, [second_file])
    except duckdb.ConversionException:
        pass
    for task in ("stg_orders", "fct_open_backlog", "send_booking_file"):
        _execute(con, _sql(task))
    # The recount reached the stock system after the stock table was built; the sync was then cleared by hand.
    con.execute("update wms.stock set units = units + 24 where item % 8 = 3")
    _execute(con, _sql("sync_warehouse_stock"))
    return con


def _numbers(con, report: str, which: int) -> dict[str, str]:
    out = {}
    for item in REPORTS[report]:
        n = con.execute(item[which]).fetchone()[0]
        out[item[0]] = "no data" if n is None else f"{'-' if n < 0 else ''}${abs(n):,.0f}" if item[1] == MONEY else f"{int(n):,}"
    return out


def _exact(con, report: str) -> bool:
    return all(con.execute(i[2]).fetchone()[0] == con.execute(i[3]).fetchone()[0] for i in REPORTS[report])


def run(strategy: str, now: str, workers: int, set_aside: bool, accept: set[str]) -> dict:
    label = STRATEGIES[strategy]
    rb, tonight = parse_runbook(sample.RUNBOOK), parse_run(sample.RUN)
    clock = datetime.fromisoformat(now)
    plan = make_plan(rb, tonight, parse_rows(sample.ROWS), clock, workers, accept)
    con = build_night()
    try:
        if set_aside:
            con.execute("insert into files.set_aside values (?, ?, ?)",
                        [sample.BAD_LINE["file"], sample.BAD_LINE["line"], DAY])
        return {"strategy": strategy, "label": label} | _replay(con, strategy, rb, plan, clock, workers)
    finally:
        con.close()


def _replay(con, strategy, rb, plan, clock, workers) -> dict:
    index = {n: i for i, n in enumerate(rb.tasks)}
    if strategy == "plan":
        todo = [{"task": s["task"], "action": s["action"], "start": datetime.fromisoformat(s["start"]),
                 "end": datetime.fromisoformat(s["end"]), "sql": s["commands"].split("\n")[:-1]}
                for s in plan["steps"]]
        after = {r["name"]: datetime.fromisoformat(r["ready"]) for r in plan["reports"] if r["ready"]
                 and r["status"] in ("late", "out")}
        guarded = {r["name"] for r in plan["reports"] if r["status"] not in ("fine",)}
    else:
        red = {t["name"] for t in plan["tasks"] if t["state"] in ("failed", "upstream_failed", "none")}
        names = {"nothing": set(), "red": red, "all": {t["name"] for t in plan["tasks"]}}[strategy]
        layout = lay_out(rb, {n: rb.tasks[n].minutes or GUESS_MINUTES for n in names}, clock, workers,
                         {n: (index[n],) for n in names})
        todo = [{"task": n, "action": "rerun", "sql": []} | layout[n] for n in names]
        after, guarded = {}, set()

    due = {t.name: datetime.combine(clock.date(), t.refresh_at) for t in rb.tasks.values() if t.refresh_at}
    seen: dict[str, dict] = {}

    def publish(name, at, first=True):
        seen[name] = {"published": at.isoformat(), "shown": _numbers(con, name, 2), "right": _exact(con, name),
                      "on_time": at <= due[name], "held": False, "first_wrong": seen.get(name, {}).get("first_wrong")}
        if first and at <= clock and not seen[name]["right"]:
            seen[name]["first_wrong"] = seen[name]["shown"]

    for name, at in due.items():
        if at <= clock:
            publish(name, at)

    events = [(s["end"], 0, index[s["task"]], s) for s in todo]
    events += [(at, 1, index[n], n) for n, at in due.items() if at > clock and n not in after]
    events += [(at, 1, index[n], n) for n, at in after.items()]
    steps, failed = [], set()
    for at, kind, _, what in sorted(events, key=lambda e: e[:3]):
        if kind == 0:
            steps.append(_step(con, rb, what, failed))
        elif what in guarded and upstream(rb, what) & failed:
            old = seen.get(what)
            seen[what] = {"published": None, "shown": None, "right": False, "on_time": False, "held": True,
                          "first_wrong": old and old["first_wrong"]}
        else:
            publish(what, at)

    doubled = sum(con.execute(f"select count(*) - count(distinct (order_line_id, load_date)) from {t}").fetchone()[0]
                  for t in ("raw.distributor_costs", "raw.shipments"))
    files = con.execute("select count(*) from outbox.booking_files").fetchone()[0]
    reports = [{"name": n, "refresh_at": at.isoformat(), "expected": _numbers(con, n, 3)} | seen[n]
               for n, at in sorted(due.items(), key=lambda d: d[1])]
    last = max((s["end"] for s in todo), default=None)
    return {"steps": steps, "reports": reports, "doubled_rows": doubled, "files_sent": files,
            "finished": last and last.isoformat()}


def _step(con, rb, s, failed: set[str]) -> dict:
    out = {"task": s["task"], "start": s["start"].isoformat(), "end": s["end"].isoformat(), "rows": 0, "removed": 0,
           "error": "", "sql": ";\n".join([*(x.rstrip(";") for x in s["sql"]), *_sql(s["task"])]) + ";"}
    if held := [n for n in rb.tasks[s["task"]].needs if n in failed]:
        failed.add(s["task"])
        return out | {"status": "skipped", "error": f"Not started, because {held[0]} did not finish."}
    try:
        out["removed"] = _execute(con, s["sql"])
        out["rows"] = _execute(con, _sql(s["task"]))
        return out | {"status": "ok"}
    except duckdb.Error as e:
        failed.add(s["task"])
        first = str(e).split("\n")[0][:300]
        return out | {"status": "failed", "error": first}


def bad_line() -> dict:
    con = build_night()
    try:
        row = con.execute("select order_line_id, qty * unit_price from files.cost_lines c join erp.order_lines o "
                          "using (order_line_id) where file = ? and line = ? and load_date = ?",
                          [sample.BAD_LINE["file"], sample.BAD_LINE["line"], DAY]).fetchone()
        return sample.BAD_LINE | {"order_line_id": row[0], "revenue": f"${row[1]:,.0f}"}
    finally:
        con.close()


