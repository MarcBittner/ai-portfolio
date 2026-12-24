"""Runs the agent over the desk's past orders and sets its bookings against what people booked."""
import json
from functools import lru_cache
from pathlib import Path

from .checks import CHECKS, CONTROLS, NAMES, Records, assess, booked_wrongly
from .line import Line, Row
from .reader import by_rules, checked, po_key, values

PERIODS = {"2026-Q3": "July to September", "2026-10": "October", "2026-11": "November"}
IDS = [k for k, _, _ in CHECKS]
# the line the first meeting agreed on: everything except a check that nobody had thought to need
START = Line(frozenset(IDS) - {"twin"}, 20000)


@lru_cache
def data() -> tuple[dict, Records]:
    raw = json.loads((Path(__file__).parent / "sample/records.json").read_text())
    rec = Records(raw["accounts"], raw["quotes"])
    orders = {o["id"]: o for o in raw["orders"]}
    for o in raw["orders"]:
        if o["desk"]:
            reading = values(checked(by_rules(o["text"]), o["text"])[0])
            rec.bookings.append({"received": o["received"], "account": o["desk"]["account"], "order": o["id"],
                                 "po": po_key(reading["po_number"] or ""), "quote": reading["quote"]})
    return orders, rec


def read(text: str, reading: dict | None = None) -> tuple[dict, dict, list[str]]:
    """Rules first. What a model found and the text confirms takes the place of the rules' value."""
    kept, _ = checked(by_rules(text), text)
    refused: list[str] = []
    if reading:
        more, refused = checked(reading, text)
        lines = more.pop("lines")
        kept = kept | more
        if lines:
            kept["lines"] = lines
    return kept, values(kept), refused


def replay_order(o: dict, reading: dict | None = None) -> dict:
    _, rec = data()
    kept, v, refused = read(o["text"], reading)
    a = assess(v, o["text"], rec, o["received"], o["id"])
    wrong = booked_wrongly(a["booking"], o["desk"]) if a["booking"] else []
    return {"kept": kept, "values": v, "refused": refused, "wrong": wrong, **a}


def row(o: dict, r: dict) -> Row:
    return Row(id=o["id"], period=o["period"], minutes=o["minutes"], value=o["value"], wrong=bool(r["wrong"]),
               stops=frozenset(r["fails"]), customer=o["customer"], note="; ".join(r["wrong"]))


@lru_cache
def base_rows() -> dict[str, Row]:
    return {i: row(o, replay_order(o)) for i, o in data()[0].items()}


def rows(readings: dict[str, dict] | None = None) -> list[Row]:
    found = dict(base_rows())
    for i, reading in (readings or {}).items():
        if o := data()[0].get(i):
            found[i] = row(o, replay_order(o, reading))
    return list(found.values())


__all__ = ["CONTROLS", "IDS", "NAMES", "PERIODS", "START", "data", "read", "replay_order", "rows"]
