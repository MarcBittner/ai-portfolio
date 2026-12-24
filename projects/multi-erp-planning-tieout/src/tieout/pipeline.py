"""Bronze, silver, gold and the tie-out, rebuilt from the raw files and the signed rules on each run."""

import copy
import hashlib
import json
import logging
from dataclasses import dataclass, field
from datetime import date, timedelta
from importlib import resources
from typing import Any

import duckdb

from .exceptions import build_exceptions
from .landing import FIRST_DAY, LAST_DAY, NAMES, Landed
from .models import LeaveOut, MapCustomer, MapItem, MixBasis, SetPack, State

log = logging.getLogger("tieout")
SQL = {
    n: resources.files("tieout").joinpath(f"sql/{n}.sql").read_text()
    for n in ("01_bronze", "02_silver", "03_gold", "04_tieout")
}
MONTHS = {"2026-06": "June 2026", "2026-07": "July 2026", "2026-08": "August 2026"}


class RuleError(ValueError):
    """A rule that must not be applied, with the reason in plain words."""


@dataclass
class Result:
    run_id: str
    gold: list[dict]
    tieout: list[dict]
    exceptions: list[dict]
    held: list[dict]
    periods: list[dict]
    steps: list[dict] = field(default_factory=list)
    con: duckdb.DuckDBPyConnection | None = None


def rows(con: duckdb.DuckDBPyConnection, sql: str, params: Any = None) -> list[dict]:
    cur = con.execute(sql, params) if params is not None else con.execute(sql)
    names = [d[0] for d in cur.description or []]
    return [dict(zip(names, r, strict=True)) for r in cur.fetchall()]


def _insert(con: duckdb.DuckDBPyConnection, table: str, columns: list[str], data: list[tuple]) -> None:
    if data:
        picks = ", ".join("unnest(?)" for _ in columns)
        con.execute(f"INSERT INTO {table} ({', '.join(columns)}) SELECT {picks}", [list(c) for c in zip(*data)])  # noqa: B905


def _insert_dicts(con: duckdb.DuckDBPyConnection, table: str, data: list[dict], columns: list[str]) -> None:
    _insert(con, table, columns, [tuple(d[c] for c in columns) for d in data])


def check_crosswalk(crosswalk: list[dict]) -> None:
    """One source item may point at one SKU on any day. Two would count its shipments twice."""
    seen: dict[tuple[str, str], list[dict]] = {}
    for x in crosswalk:
        for y in seen.setdefault((x["source"], x["item"]), []):
            if x["valid_from"] <= y["valid_to"] and y["valid_from"] <= x["valid_to"]:
                raise RuleError(
                    f"{NAMES[x['source']]} item {x['item']} already points at {y['sku']} on those days. "
                    f"Pointing it at {x['sku']} too would count its shipments twice."
                )
        seen[x["source"], x["item"]].append(x)


def apply_rules(masters: dict, state: State) -> tuple[dict, dict[str, list[tuple]]]:
    m = {k: copy.deepcopy(masters[k]) for k in masters}
    skus = {p["sku"] for p in m["products"]}
    customers = {c["key"] for c in m["customers"]}
    families = {f["family"] for f in m["families"]}
    extra: dict[str, list[tuple]] = {"left_out": [], "pack_confirmed": [], "mix_basis": []}
    done: set[tuple] = set()
    family_of = {p["sku"]: p["family"] for p in m["products"]}
    family_name = {f["code"]: f["family"] for f in m["families"]}
    history = {i["item"]: family_name.get(i["family_code"]) for i in m["item_master"] if i["source"] == "jde"}

    def once(*key: str) -> None:
        if key in done:
            raise RuleError(f"There are two rules for {key[-1]}. Undo one of them first.")
        done.add(key)

    for d in state.decisions:
        if isinstance(d, MapItem):
            if d.sku not in skus:
                raise RuleError(f"{d.sku} is not an enterprise SKU.")
            home = history.get(d.item) if d.source == "jde" else None
            if home and family_of[d.sku] != home:
                raise RuleError(
                    f"{NAMES['jde']} counts {d.item} under {home}, and {d.sku} is {family_of[d.sku]}. "
                    "That would move sales from one family to another."
                )
            once("item", d.source, d.item)
            m["item_crosswalk"].append(
                {"source": d.source, "item": d.item, "sku": d.sku, "valid_from": "2020-01-01", "valid_to": "9999-12-31"}
            )
        elif isinstance(d, LeaveOut):
            if d.source == "jde":
                raise RuleError(
                    f"{d.item} is part of the history that splits the family totals. "
                    "Left out, its share would land on the other SKUs. Map it to a SKU or keep it held."
                )
            once("item", d.source, d.item)
            extra["left_out"].append((d.source, d.item, d.reason))
        elif isinstance(d, SetPack):
            once("pack", d.source, d.unit, d.item)
            hits = [i for i in m["item_master"] if (i["source"], i["item"], i["unit"]) == (d.source, d.item, d.unit)]
            for i in hits:
                i["eaches"] = d.eaches
            if not hits:
                m["item_master"].append(
                    {
                        "source": d.source,
                        "item": d.item,
                        "descr": "",
                        "gtin": "",
                        "unit": d.unit,
                        "eaches": d.eaches,
                        "family_code": None,
                    }
                )
            if d.confirmed:
                extra["pack_confirmed"].append((d.source, d.item, d.unit))
        elif isinstance(d, MapCustomer):
            if d.key not in customers:
                raise RuleError(f"{d.key} is not an enterprise customer.")
            if any((c["source"], c["customer"]) == (d.source, d.customer) for c in m["customer_crosswalk"]):
                raise RuleError(f"{NAMES[d.source]} customer {d.customer} is already mapped.")
            m["customer_crosswalk"].append({"source": d.source, "customer": d.customer, "key": d.key, "name": ""})
        elif isinstance(d, MixBasis):
            if d.customer not in customers or d.family not in families:
                raise RuleError(f"{d.customer} with {d.family} is not a known customer and family.")
            once("mix", d.customer, d.family)
            extra["mix_basis"].append((d.customer, d.family, d.basis))
    check_crosswalk(m["item_crosswalk"])
    return m, extra


def _calendar(kind: str) -> tuple[list[tuple], list[dict]]:
    first, last = date.fromisoformat(FIRST_DAY), date.fromisoformat(LAST_DAY)
    days, seen = [], {}
    for n in range((last - first).days + 1):
        d = first + timedelta(n)
        fiscal = "P7" if n < 28 else "P8"
        period = fiscal if kind == "fiscal" else d.isoformat()[:7]
        days.append((d.isoformat(), fiscal, period, d.weekday() < 5))
        seen.setdefault(period, [d, d])[1] = d
    periods = []
    for key, (a, b) in seen.items():
        whole = kind == "fiscal" or (a.day == 1 and (b + timedelta(1)).day == 1)
        periods.append(
            {
                "key": key,
                "name": MONTHS.get(key, f"Period {key[1:]}"),
                "from": a.isoformat(),
                "to": b.isoformat(),
                "complete": whole,
            }
        )
    return days, periods


def input_id(landed: dict[str, Landed], state: State) -> str:
    """The same files, rules and calendar always give the same id, so a number can be traced to its inputs."""
    blob = {
        "files": {k: [v.sha256, v.manifest.model_dump() if v.manifest else None] for k, v in sorted(landed.items())},
        "calendar": state.calendar,
        "rules": sorted(json.dumps(d.model_dump(), sort_keys=True) for d in state.decisions),
    }
    return hashlib.sha256(json.dumps(blob, sort_keys=True).encode()).hexdigest()[:12]


def compute(landed: dict[str, Landed], masters: dict, state: State) -> Result:
    m, extra = apply_rules(masters, state)
    run_id = input_id(landed, state)
    steps: list[dict] = []

    def step(name: str, **facts: Any) -> None:
        entry = {"run_id": run_id, "step": name, **facts}
        steps.append(entry)
        log.info(json.dumps(entry))

    con = duckdb.connect(":memory:", config={"threads": 1, "memory_limit": "96MB"})
    con.execute(SQL["01_bronze"])
    for source, x in landed.items():
        man = x.manifest
        assert man is not None
        _insert(
            con,
            "bronze_line",
            [
                "source",
                "line_no",
                "raw",
                "doc",
                "item",
                "customer",
                "qty",
                "amount",
                "unit",
                "currency",
                "ship_date",
                "fiscal",
                "family_code",
            ],
            [
                (
                    source,
                    i.line_no,
                    i.raw,
                    i.doc,
                    i.item,
                    i.customer,
                    i.qty,
                    i.amount,
                    i.unit,
                    i.currency,
                    i.day,
                    i.fiscal,
                    i.family_code,
                )
                for i in x.lines
            ],
        )
        _insert(
            con,
            "bronze_control",
            ["source", "file", "row_count", "qty", "amount", "currency"],
            [(source, man.file, man.rows, man.qty, man.amount, x.lines[0].currency if x.lines else "USD")],
        )
        step("bronze", source=source, file=man.file, sha256=x.sha256[:12], rows=len(x.lines))
    _insert_dicts(con, "product", m["products"], ["sku", "descr", "family", "case_pack", "price_cents", "gtin"])
    _insert_dicts(con, "customer", m["customers"], ["key", "name", "channel"])
    _insert_dicts(con, "family", m["families"], ["code", "family"])
    _insert_dicts(
        con, "item_master", m["item_master"], ["source", "item", "descr", "gtin", "unit", "eaches", "family_code"]
    )
    _insert_dicts(con, "item_crosswalk", m["item_crosswalk"], ["source", "item", "sku", "valid_from", "valid_to"])
    _insert_dicts(con, "customer_crosswalk", m["customer_crosswalk"], ["source", "customer", "key", "name"])
    _insert_dicts(con, "fx", m["fx"], ["currency", "rate_e4"])
    _insert(con, "left_out", ["source", "item", "reason"], extra["left_out"])
    _insert(con, "pack_confirmed", ["source", "item", "unit"], extra["pack_confirmed"])
    _insert(con, "mix_basis", ["customer", "family", "basis"], extra["mix_basis"])
    days, periods = _calendar(state.calendar)
    _insert(con, "calendar", ["day", "fiscal", "period", "workday"], days)

    con.execute(SQL["02_silver"])
    n = rows(con, "SELECT count(*) AS n, count(*) FILTER (reason IS NOT NULL) AS held FROM silver_recorded")[0]
    step("silver", rows=n["n"], held_or_left_out=n["held"])
    con.execute(SQL["03_gold"])
    n = rows(con, "SELECT count(*) AS n, count(*) FILTER (is_split) AS s FROM gold_line")[0]
    step("gold", rows=n["n"], split_rows=n["s"])
    con.execute(SQL["04_tieout"])
    tie = rows(con, "SELECT * FROM tieout")
    for t in tie:
        t["name"] = NAMES[t["source"]]
        step("tieout", source=t["source"], diff_qty=t["diff_qty"], diff_amount=t["diff_amount"], held=t["held_amount"])
    gold = rows(
        con,
        """
        SELECT sku, customer, period, source, is_split, CAST(sum(units) AS BIGINT) AS units,
               CAST(sum(usd_cents) AS BIGINT) AS usd_cents
        FROM gold_line GROUP BY ALL ORDER BY sku, customer, period, source""",
    )
    chosen = {(d.source, d.item) for d in state.decisions if isinstance(d, MapItem)}
    held = rows(con, "SELECT source, reason, usd_cents FROM held")
    return Result(run_id, gold, tie, build_exceptions(con, m, chosen), held, periods, steps, con)
