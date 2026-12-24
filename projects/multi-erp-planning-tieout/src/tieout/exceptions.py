"""Turns held lines into a short queue: one entry per decision, with the evidence for it."""

import re
from difflib import SequenceMatcher
from typing import Any

import duckdb

from .landing import NAMES

FILLER = {"ct", "the", "and", "bottle", "of"}


def _rows(con: duckdb.DuckDBPyConnection, sql: str, params: Any = None) -> list[dict]:
    cur = con.execute(sql, params) if params is not None else con.execute(sql)
    names = [d[0] for d in cur.description or []]
    return [dict(zip(names, r, strict=True)) for r in cur.fetchall()]


def words(text: str) -> set[str]:
    t = re.sub(r"(\d)\s+(ml|l|ct)\b", r"\1\2", text.lower())
    return {w for w in re.findall(r"[a-z0-9]+", t) if w not in FILLER and not re.fullmatch(r"\d+ct", w)}


def likeness(a: str, b: str) -> float:
    x, y = words(a), words(b)
    if not x or not y:
        return 0.0
    return len(x & y) / len(x | y)


def build_exceptions(con: duckdb.DuckDBPyConnection, masters: dict, chosen: set[tuple[str, str]]) -> list[dict]:
    found = _rows(
        con,
        """
        SELECT source, reason AS kind,
               CASE WHEN reason IN ('item', 'pack', 'mix_item') THEN item END AS item,
               CASE WHEN reason = 'pack' THEN unit END AS unit,
               CASE WHEN reason = 'customer' THEN source_customer END AS source_customer,
               CASE WHEN reason = 'mix' THEN customer END AS customer,
               CASE WHEN reason = 'mix' THEN family END AS family,
               count(*) AS lines, CAST(sum(usd_cents) AS BIGINT) AS usd_cents,
               CAST(sum(abs(usd_cents)) AS BIGINT) AS size,
               CAST(sum(src_qty) AS BIGINT) AS src_qty
        FROM held WHERE reason <> 'left_out' GROUP BY ALL
        ORDER BY size DESC, kind, item, source_customer, customer, family""",
    )
    for e in found:
        e["id"] = "|".join(
            str(e[k] or "") for k in ("kind", "source", "item", "unit", "source_customer", "customer", "family")
        )
        e["source_name"] = NAMES[e["source"]]
        if e["kind"] in ("item", "mix_item"):
            _item(con, masters, e)
        elif e["kind"] == "pack":
            _pack(con, masters, e)
            # A price that is off after a person chose the SKU points at that choice, not at the pack size.
            e["sku_by_rule"] = (e["source"], e["item"]) in chosen
        elif e["kind"] == "customer":
            _customer(masters, e)
        else:
            _mix(con, masters, e)
    return found


def _item(con: duckdb.DuckDBPyConnection, masters: dict, e: dict) -> None:
    master = next((i for i in masters["item_master"] if (i["source"], i["item"]) == (e["source"], e["item"])), None)
    e["descr"], e["gtin"] = (master["descr"], master["gtin"]) if master else ("", "")
    if e["kind"] == "mix_item":
        code = master["family_code"] if master else ""
        e["history_family"] = next((f["family"] for f in masters["families"] if f["code"] == code), code)
        got = _rows(con, "SELECT sum(units) AS u, sum(usd_cents) AS a FROM silver_history WHERE item = ?", [e["item"]])[
            0
        ]
        e["price_cents"] = round(got["a"] / got["u"]) if got["u"] else None
    else:
        got = _rows(
            con,
            """
            SELECT sum(units) AS u, sum(usd_cents) AS a FROM silver_priced
            WHERE source = ? AND item = ? AND src_qty > 0""",
            [e["source"], e["item"]],
        )[0]
        e["price_cents"] = round(got["a"] / got["u"]) if got["u"] else None
    out = []
    for p in masters["products"]:
        if e["kind"] == "mix_item" and p["family"] != e["history_family"]:
            continue
        same = bool(e["gtin"]) and p["gtin"] == e["gtin"]
        like = likeness(e["descr"], p["descr"])
        if same or like >= 0.3:
            out.append(
                {
                    "sku": p["sku"],
                    "descr": p["descr"],
                    "gtin_match": same,
                    "likeness": round(like, 2),
                    "price_cents": p["price_cents"],
                }
            )
    out.sort(key=lambda c: (-c["gtin_match"], -c["likeness"], c["sku"]))
    e["candidates"] = out[:3]


def _pack(con: duckdb.DuckDBPyConnection, masters: dict, e: dict) -> None:
    got = _rows(
        con,
        "SELECT * FROM price_check WHERE source=? AND item=? AND unit=? ORDER BY abs(ratio - 1) DESC",
        [e["source"], e["item"], e["unit"]],
    )
    if not got:
        sku = _rows(
            con,
            "SELECT any_value(sku) AS sku FROM silver_priced WHERE source = ? AND item = ?",
            [e["source"], e["item"]],
        )[0]["sku"]
        e.update(sku=sku, eaches=None, price_cents=None, list_cents=None, suggest=None)
    else:
        c = got[0]
        implied = c["usd_cents"] / (c["src_qty"] * c["price_cents"])
        e.update(
            sku=c["sku"],
            eaches=c["eaches"],
            list_cents=c["price_cents"],
            price_cents=round(c["usd_cents"] / (c["src_qty"] * c["eaches"])),
        )
        e["suggest"] = max(1, round(implied))
        pack = next(p["case_pack"] for p in masters["products"] if p["sku"] == c["sku"])
        if 0.6 <= implied / pack <= 1.67:
            e["suggest"] = pack
    e["descr"] = next((p["descr"] for p in masters["products"] if p["sku"] == e["sku"]), "")


def _customer(masters: dict, e: dict) -> None:
    name = next(
        (
            c["name"]
            for c in masters["unmapped_customer_names"]
            if (c["source"], c["customer"]) == (e["source"], e["source_customer"])
        ),
        "",
    )
    e["descr"] = name
    scored = [
        {
            "key": c["key"],
            "name": c["name"],
            "channel": c["channel"],
            "likeness": round(SequenceMatcher(None, name.lower(), c["name"].lower()).ratio(), 2) if name else 0.0,
        }
        for c in masters["customers"]
    ]
    e["candidates"] = sorted(scored, key=lambda c: (-c["likeness"], c["key"]))[:3]


def _mix(con: duckdb.DuckDBPyConnection, masters: dict, e: dict) -> None:
    who = next(c for c in masters["customers"] if c["key"] == e["customer"])
    e["customer_name"], e["channel"] = who["name"], who["channel"]
    got = _rows(
        con,
        """
        SELECT basis, sku, CAST(sum(units) AS BIGINT) AS units, bool_or(sku IS NULL) AS gap FROM mix
        WHERE customer = ? AND family = ? AND basis <> 'own' GROUP BY basis, sku HAVING sum(units) > 0 ORDER BY sku""",
        [e["customer"], e["family"]],
    )
    options = []
    for basis in ("recorded", "channel", "all"):
        part = [g for g in got if g["basis"] == basis]
        if part and not any(g["gap"] for g in part):
            total = sum(g["units"] for g in part)
            options.append(
                {
                    "basis": basis,
                    "units": total,
                    "mix": [{"sku": g["sku"], "share": round(g["units"] / total, 4)} for g in part],
                }
            )
    e["options"] = options
