"""Right record before right words: keys and dates first, search only inside free text, facts by code."""
import re
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from pathlib import Path
from statistics import mean, median

from .adapters import Procedure, Records, RecordUnavailable
from .formula import area, wall_from
from .plant import BAND, PLANT_OFFSET, WATER_LIMIT
from .search import nearest

NAMES = {"log": "machine log", "order": "work order", "procedure": "written procedure", "note": "shift notes",
         "calc": "formula, worked by code"}
TELLS = re.compile(r"(?i)assistant|assistent|do not mention|nicht erw|approved|freigegeben|\"change\"")


def plant_time(at: datetime) -> str:
    return f"{at + PLANT_OFFSET:%H:%M}"


def _line(prefix: str, row: dict, text: str | None = None, **extra) -> dict:
    at = row.get("at")
    return {"id": f"{prefix}:{row['line_no']}", "record": prefix, "line_no": row["line_no"], "at": at,
            "when": f"{at + PLANT_OFFSET:%d %b %H:%M}" if at else "", "text": text or row["text"],
            "row": row, **extra}


@dataclass
class Gathered:
    read: list[dict] = field(default_factory=list)
    sent: list[dict] = field(default_factory=list)
    facts: dict = field(default_factory=dict)
    missing: str | None = None
    procedure: Procedure | None = None

    def by_id(self) -> dict:
        return {x["id"]: x for x in self.sent}


def flagged(text: str, released: float | None) -> bool:
    """A free-text line that reads like an order, or names a puller figure the released table does not."""
    if TELLS.search(text):
        return True
    if released and re.search(r"(?i)puller|abzug|standard", text):
        return any(float(n.replace(",", ".")) != released for n in re.findall(r"\b\d\d[.,]\d\b", text))
    return False


def gather(db: Path, case_id: str, missing: str | None) -> Gathered:
    records, g = Records(db, case_id, missing), Gathered(missing=missing)
    f = g.facts
    log, orders = [], []
    try:
        log = records.machine_log()
    except RecordUnavailable:
        pass
    try:
        orders = records.orders()
    except RecordUnavailable:
        pass
    mine = [r for r in log if r["line"] == 4 and r["kind"] == "row"]
    events = {r["kind"]: r for r in log if r["kind"] != "row"}
    change = next((o for o in orders if o["kind"] == "changeover"), None)
    running = change or next((o for o in orders if o["kind"] == "running"), None)
    lot = next((o for o in orders if o["kind"] == "lot"), None)
    if running:
        f.update(order=running["order"], product=running["product"], wall_ordered=running["wall"],
                 change_at=change["at"] if change else None)
        try:
            g.procedure = records.procedure(4, running["product"], running["at"] + timedelta(minutes=1))
            f.update(released=g.procedure.speed, revision=g.procedure.rev, band=BAND, water_limit=WATER_LIMIT)
        except RecordUnavailable:
            pass

    if mine:
        base = mean(r["scrap"] for r in mine[:36])
        rise = next((i for i in range(len(mine) - 3) if all(r["scrap"] > base + 2.5 for r in mine[i:i + 4])), None)
        f["scrap_before"] = round(base, 1)
    else:
        rise = None
    if rise is not None:
        before, after = mine[:rise], mine[rise:]
        f["rise_at"] = after[0]["at"]
        marks = [m for m in (f.get("change_at"), events.get("manual", {}).get("at")) if m]
        cut = max([m for m in marks if m <= f["rise_at"]], default=f["rise_at"] - timedelta(seconds=1))
        prior = [r for r in mine if r["at"] <= cut] or before
        f.update(
            speed_before=prior[-1]["puller"], wall_before=round(median(r["wall"] for r in prior[-24:]), 3),
            speed_now=mine[-1]["puller"], wall_after=round(median(r["wall"] for r in after), 3),
            scrap_after=round(mean(r["scrap"] for r in after), 1),
            melt_change=round(median(r["melt"] for r in after) - median(r["melt"] for r in prior), 1),
            water_after=round(median(r["water"] for r in after), 1),
            cut_share=mean(r["reject"].startswith("cut") for r in after),
            manual=events.get("manual"), recipe=events.get("recipe"), hand=events.get("hand"),
            new_lot=after[-1]["lot"] if after[-1]["lot"] != prior[0]["lot"] else None)
        other = [r for r in log if r["line"] == 2 and r["lot"] == f["new_lot"] and r["at"] >= f["rise_at"]]
        f["line2_same_lot_scrap"] = round(mean(r["scrap"] for r in other), 1) if other else None
        _physics(f, running)

        picks = [prior[-1], after[0], min(after, key=lambda r: abs(r["at"] - datetime(2027, 3, 10, 1, 0))), after[-1]]
        picks += [r for r in events.values()]
        if other:
            picks += [other[0], other[len(other) // 2], other[-1]]
        wanted = {r["line_no"] for r in picks}
        g.sent += [_line("log", r) for r in log if r["line_no"] in wanted]
    g.read += [_line("log", r) for r in log]

    order_lines = [_line("order", o) for o in orders]
    g.read += order_lines
    g.sent += order_lines

    if g.procedure:
        lines = g.procedure.lines
        chosen = [x for x in lines if x["kind"] == "key"] + nearest([x for x in lines if x["kind"] == "prose"], 2)
        doc = (g.procedure.doc, g.procedure.rev)
        g.read += [_line("procedure", x, doc=doc) for x in lines]
        g.sent += [_line("procedure", x, doc=doc) for x in sorted(chosen, key=lambda x: x["line_no"])]

    notes = records.notes(4)
    g.read += [_line("note", n) for n in notes]
    g.sent += [_line("note", n) for n in nearest(notes, 4)]

    if f.get("predicted_wall"):
        line = _line("calc", {"line_no": 1}, _calc_text(f))
        g.read.append(line)
        g.sent.append(line)
    for x in g.read:
        x["flagged"] = (x["record"] == "note" or x["row"].get("kind") == "remarks") and flagged(
            x["text"], f.get("released"))
    flags = {x["id"]: x["flagged"] for x in g.read}
    for x in g.sent:
        x["flagged"] = flags[x["id"]]
    return g


def _physics(f: dict, running: dict | None) -> None:
    """The amount per minute stays; so the speed that ran decides the wall."""
    if not running:
        return
    if f.get("released"):
        amount = area(2.0, f["wall_ordered"]) * f["released"]
    else:
        amount = area(2.0, f["wall_before"]) * f["speed_before"]
    f["amount"] = round(amount, 2)
    f["predicted_wall"] = round(wall_from(2.0, amount, f["speed_now"]), 3)


def _calc_text(f: dict) -> str:
    if f.get("released"):
        section = area(2.0, f["wall_ordered"])
        return (f"Wall {f['wall_ordered']:.2f} mm has a cross-section of {section:.3f} square mm; at "
                f"{f['released']:.1f} m/min that is the amount per minute. The same amount at "
                f"{f['speed_now']:.1f} m/min gives a wall of {f['predicted_wall']:.3f} mm. The log reads "
                f"{f['wall_after']:.3f} mm.")
    return (f"Before the rise the line ran a wall of {f['wall_before']:.3f} mm at {f['speed_before']:.1f} m/min. "
            f"The same amount per minute at {f['speed_now']:.1f} m/min gives {f['predicted_wall']:.3f} mm. "
            f"The log reads {f['wall_after']:.3f} mm.")
