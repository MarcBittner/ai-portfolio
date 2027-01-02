"""The MCP server: three read only tools. Each runs the SQL that MetricFlow printed while building."""

import functools
import json
import logging
from pathlib import Path
from typing import Annotated, Literal

from mcp.server.fastmcp import FastMCP
from mcp.types import ToolAnnotations
from pydantic import BaseModel, Field

from loangate import asks, db

HERE = Path(__file__).resolve().parent
CATALOG = json.loads((HERE / "catalog.json").read_text())
MAX_ROWS = 50

Change = Literal["today", "one_property", "main_property"]
Measure = Literal["balance", "late_balance", "late_share"]
Split = Literal["none", "month", "branch", "county"]
County = Literal["Ashby", "Birchfield", "Carrow", "Dunmore", "Elkton", "Fairview"]
Branch = Literal["Depot Square", "Hillcrest", "Main Street", "Riverside"]
Period = Annotated[str, Field(pattern=r"^2026(-(0[1-9]|1[0-2]))?$")]

log = logging.getLogger("loangate.tools")
server = FastMCP("loan-tools", log_level="WARNING")
READ_ONLY = ToolAnnotations(readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False)


class MeasureInfo(BaseModel):
    name: str
    label: str
    description: str
    splits: list[str]


class Measures(BaseModel):
    measures: list[MeasureInfo]


class Value(BaseModel):
    group: str
    balance_cents: int | None = None
    late_cents: int | None = None


class Figure(BaseModel):
    answered: bool
    values: list[Value]
    reason: str | None = None
    command: str
    sql: str | None = None


class Loan(BaseModel):
    loan_id: str
    balance_cents: int
    days_late: int
    late: bool
    times_counted: int
    main_county: str
    other_counties: list[str]


class Rows(BaseModel):
    answered: bool
    reason: str | None = None
    total_rows: int
    balance_cents: int
    late_cents: int
    rows: list[Loan]
    command: str
    sql: str | None = None


@functools.cache
def saved(change: str) -> dict:
    return json.loads((HERE / "saved_sql" / f"{change}.json").read_text())


def refusal(message: str) -> str:
    """MetricFlow's own words, without its list of suggestions and the echo of the query."""
    text = message.split("Message:", 1)[-1].split("Suggestions:", 1)[0]
    return " ".join(text.split())


def look_up(change: str, ask: dict) -> dict:
    query = saved(change)["queries"].get(asks.key(ask))
    if query is None:
        raise ValueError("No saved query for this combination: the tools answer the tested questions only.")
    return query


@server.tool(annotations=READ_ONLY, structured_output=True)
def list_measures(change: Change) -> Measures:
    """The measures the bank's file lists, and what each can be split by under this version of the file."""
    county = asks.key(asks.figure_ask({"measure": "balance", "split": "county", "period": "2026-12"}))
    joins = "sql" in saved(change)["queries"][county]
    splits = [s for s in CATALOG["splits"] if s != "county" or joins]
    log.info("tool=list_measures change=%s", change)
    return Measures(measures=[MeasureInfo(**{k: m[k] for k in ("name", "label", "description")}, splits=splits)
                              for m in CATALOG["measures"]])


@server.tool(annotations=READ_ONLY, structured_output=True)
def query_measure(change: Change, measure: Measure, split: Split, period: Period,
                  county: County | None = None, branch: Branch | None = None) -> Figure:
    """One listed measure at a month end, as cents. A share comes as late cents and all cents."""
    ask = asks.figure_ask({"measure": measure, "split": split, "period": period, "county": county, "branch": branch})
    query = look_up(change, ask)
    log.info("tool=query_measure change=%s key=%r answered=%s", change, asks.key(ask), "sql" in query)
    if "refused" in query:
        return Figure(answered=False, values=[], reason=refusal(query["refused"]), command=query["command"])
    values = []
    for row in db.rows(query["sql"]):
        if split == "month":
            group = row["metric_time__month"].strftime("%Y-%m")
        else:
            group = "all" if split == "none" else row[asks.GROUP_BY[split][0]]
        values.append(Value(group=group, balance_cents=row.get("balance"), late_cents=row.get("late_balance")))
    return Figure(answered=True, values=sorted(values, key=lambda v: v.group), command=query["command"],
                  sql=query["sql"])


@server.tool(annotations=READ_ONLY, structured_output=True)
def rows_behind(change: Change, period: Period, county: County | None = None) -> Rows:
    """The loans a figure was summed from, at most 50 of them, with the full number stated."""
    ask = asks.rows_ask(county, period)
    query = look_up(change, ask)
    log.info("tool=rows_behind change=%s key=%r answered=%s", change, asks.key(ask), "sql" in query)
    if "refused" in query:
        return Rows(answered=False, reason=refusal(query["refused"]), total_rows=0, balance_cents=0, late_cents=0,
                    rows=[], command=query["command"])
    summed = db.rows(query["sql"])
    ids = [row["loan"] for row in summed]
    facts = {row["loan_id"]: row for row in db.rows(
        "select loan_id, balance_cents, days_late from loan_month "
        "where strftime(month_end, '%Y-%m') = ? and list_contains(?, loan_id)", [period, ids])}
    counties: dict[str, list[tuple[bool, str]]] = {}
    for row in db.rows("select loan_id, county, is_main from property where list_contains(?, loan_id) "
                       "order by property_id", [ids]):
        counties.setdefault(row["loan_id"], []).append((row["is_main"], row["county"]))
    loans = []
    for row in summed:
        fact, places = facts[row["loan"]], counties[row["loan"]]
        loans.append(Loan(
            loan_id=row["loan"], balance_cents=fact["balance_cents"], days_late=fact["days_late"],
            late=row["late_balance"] > 0, times_counted=row["balance"] // fact["balance_cents"],
            main_county=next(c for main, c in places if main),
            other_counties=[c for main, c in places if not main]))
    loans.sort(key=lambda x: (-x.times_counted, not x.other_counties, not x.late, -x.balance_cents, x.loan_id))
    return Rows(answered=True, total_rows=len(loans), balance_cents=sum(row["balance"] for row in summed),
                late_cents=sum(row["late_balance"] for row in summed), rows=loans[:MAX_ROWS],
                command=query["command"], sql=query["sql"])
