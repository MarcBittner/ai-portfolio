"""Read the customer's exports. A file that cannot be trusted stops here, with the rows named."""
import csv
import io
import re
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, datetime
from math import isfinite
from statistics import median

from . import rules
from .matching import key

MAX_FILE_BYTES = 8 * 1024 * 1024
MAX_ROWS = 12_000
CM_PER_INCH = 2.54
# A pole much thicker than its class is not a thick pole, it is another unit.
UNIT_RATIO = 1.6

SOURCES = {"measured": "measured", "field": "measured", "from drawing": "drawing", "drawing": "drawing",
           "assumed": "assumed", "": "assumed"}
STATES = {"open": "open", "planned": "open", "done": "done", "completed": "done", "complete": "done",
          "cancelled": "cancelled", "canceled": "cancelled", "moved": "moved", "deferred": "moved"}


class ImportStopped(Exception):
    def __init__(self, kind: str, message: str, file: str = "", rows: list[dict] | None = None, fix: str = ""):
        super().__init__(message)
        self.detail = {"kind": kind, "message": message, "file": file, "rows": (rows or [])[:50],
                       "row_count": len(rows or []), "fix": fix}


@dataclass(frozen=True)
class Column:
    name: str
    kind: str = "text"
    need: str = ""  # "always", "loads" (needed unless the row has a factor from the customer's model) or ""
    also: tuple[str, ...] = ()
    low: float | None = None
    high: float | None = None
    default: float | str | None = None


POLES = [
    Column("pole_id", need="always", also=("pole", "id", "structure_id", "asset_id", "pole_number")),
    Column("circuit", also=("feeder", "line", "circuit_id")),
    Column("district", also=("region", "area")),
    Column("latitude", "number", "always", ("lat", "y"), -90, 90),
    Column("longitude", "number", "always", ("lon", "lng", "long", "x"), -180, 180),
    Column("construction_grade", need="always", also=("grade",)),
    Column("length_ft", "number", "loads", ("length", "pole_length", "height_ft"), 30, 60),
    Column("pole_class", need="loads", also=("class",)),
    Column("species", need="loads", also=("wood", "wood_species")),
    Column("year_set", "number", "loads", ("install_year", "year_installed", "year"), 1900, 2100),
    Column("elevation_ft", "number", "loads", ("elevation",), -300, 14000),
    Column("groundline_circumference_in", "number", also=("circumference", "groundline_circumference", "circ_in"),
           low=5, high=300),
    Column("groundline_circumference_source"),
    Column("groundline_circumference_date", "date"),
    Column("remaining_shell_in", "number", also=("shell", "shell_in"), low=0.1, high=30),
    Column("remaining_shell_source"),
    Column("remaining_shell_date", "date"),
    Column("span_back_ft", "number", "loads", ("back_span",), 0, 2000),
    Column("span_ahead_ft", "number", "loads", ("ahead_span", "forward_span"), 0, 2000),
    Column("span_source"),
    Column("span_date", "date"),
    Column("line_angle_deg", "number", "loads", ("line_angle", "angle"), 0, 90),
    Column("line_angle_source"),
    Column("line_angle_date", "date"),
    Column("conductor_count", "number", "loads", ("conductors", "wires"), 1, 20),
    Column("conductor_diameter_in", "number", "loads", ("conductor_diameter",), 0.05, 4),
    Column("conductor_height_ft", "number", "loads", ("conductor_height",), 5, 60),
    Column("conductor_weight_lb_ft", "number", low=0, high=10, default=0),
    Column("conductor_offset_ft", "number", low=0, high=10, default=0),
    Column("conductor_tension_lb", "number", "loads", ("tension", "conductor_tension"), 0, 20000),
    Column("conductor_tension_source"),
    Column("conductor_tension_date", "date"),
    Column("cable_count", "number", also=("comm_count", "cables"), low=0, high=20, default=0),
    Column("cable_diameter_in", "number", also=("comm_diameter_in",), low=0, high=10, default=0),
    Column("cable_diameter_source"),
    Column("cable_diameter_date", "date"),
    Column("cable_height_ft", "number", low=0, high=60, default=0),
    Column("cable_tension_lb", "number", low=0, high=10000, default=0),
    Column("equipment", default=""),
    Column("equipment_weight_lb", "number", low=0, high=10000, default=0),
    Column("equipment_offset_ft", "number", low=0, high=10, default=0),
    Column("equipment_height_ft", "number", low=0, high=60, default=0),
    Column("equipment_area_sqft", "number", low=0, high=100, default=0),
    Column("equipment_face", default="round"),
    Column("model_safety_factor", "number", also=("safety_factor", "model_sf"), low=0, high=100),
    Column("result_date", "date"),
]
PLAN = [
    Column("pole_id", need="always", also=("pole", "id", "structure_id", "asset_id", "pole_number")),
    Column("planned_year", "number", "always", ("year",), 2000, 2100),
    Column("cost", "number", "always", ("planned_cost", "estimate", "budget"), 1, 10_000_000),
    Column("reason", default="", also=("remark",)),
    Column("sent_for_check", "date", also=("requested", "sent_date")),
]
ORDERS = [
    Column("order_id", need="always", also=("work_order", "wo", "wo_number", "order", "order_number")),
    Column("pole_ref", need="always", also=("pole_id", "pole", "structure", "location", "asset")),
    Column("latitude", "number", also=("lat", "y"), low=-90, high=90),
    Column("longitude", "number", also=("lon", "lng", "long", "x"), low=-180, high=180),
    Column("circuit", default="", also=("feeder", "line")),
    Column("district", default="", also=("region", "area")),
    Column("planner", default="", also=("desk", "owner", "planner_desk")),
    Column("order_type", default="replace", also=("type", "work_type")),
    Column("state", need="always", also=("status",)),
    Column("changed_date", "date", also=("status_date", "last_changed", "updated")),
    Column("due_date", "date", also=("due", "scheduled", "scheduled_date")),
    Column("new_date", "date", also=("moved_to", "new_due_date")),
]
FILES = {"poles": POLES, "plan": PLAN, "orders": ORDERS}
FILE_NAMES = {"poles": "poles.csv", "plan": "plan.csv", "orders": "work_orders.csv"}


@dataclass
class Table:
    kind: str
    name: str
    columns: list[str]
    rows: list[list[str]] = field(default_factory=list)


def _plain(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", name.strip().lower()).strip("_")


def read(kind: str, name: str, text: str) -> Table:
    if len(text.encode()) > MAX_FILE_BYTES:
        raise ImportStopped("too_large", f"{name} is {len(text.encode()) / 1048576:.1f} MB. The limit is "
                            f"{MAX_FILE_BYTES // 1048576} MB for one file. Export fewer columns or one district.", kind)
    text = text.lstrip("\ufeff")
    if not text.strip():
        raise ImportStopped("empty", f"{name} is empty. Nothing was loaded.", kind)
    head = text.split("\n", 1)[0]
    delimiter = max(",;\t|", key=head.count)
    try:
        lines = [row for row in csv.reader(io.StringIO(text, newline=""), delimiter=delimiter)
                 if any(c.strip() for c in row)]
    except csv.Error as error:
        raise ImportStopped("unreadable", f"{name} is not a readable CSV file: {error}.", kind) from None
    if len(lines) < 2:
        raise ImportStopped("empty", f"{name} has a header but no rows. Nothing was loaded.", kind)
    if len(lines) - 1 > MAX_ROWS:
        raise ImportStopped("too_many", f"{name} has {len(lines) - 1:,} rows. The limit is {MAX_ROWS:,}.", kind)
    width = len(lines[0])
    return Table(kind, name, [c.strip() for c in lines[0]], [(r + [""] * width)[:width] for r in lines[1:]])


def suggest(table: Table) -> dict[str, str]:
    """Best guess of which column of the file holds each field."""
    plain = {_plain(c): c for c in reversed(table.columns)}
    out = {}
    for column in FILES[table.kind]:
        for name in (column.name, *column.also):
            if name in plain and plain[name] not in out.values():
                out[column.name] = plain[name]
                break
    return out


def _number(text: str) -> float:
    value = float(re.sub(r"[$,\s]", "", text))
    if not isfinite(value):
        raise ValueError(text)
    return value


def _date(text: str) -> date:
    text = text.strip()
    try:
        return date.fromisoformat(text[:10])
    except ValueError:
        return datetime.strptime(text, "%m/%d/%Y").date()


def _stop_rows(kind: str, name: str, what: str, bad: list[dict]) -> None:
    if bad:
        few = ", ".join(str(b["row"]) for b in bad[:8]) + (" and more" if len(bad) > 8 else "")
        raise ImportStopped("values", f"{name}: {what} in {len(bad)} place{'s' * (len(bad) > 1)} (row {few}).",
                            kind, bad)


def convert(table: Table, mapping: dict[str, str]) -> list[dict]:
    where = {c: i for i, c in enumerate(table.columns)}
    spec = {c.name: c for c in FILES[table.kind]}
    used = {f: where[c] for f, c in mapping.items() if f in spec and c in where}
    factor_at = used.get("model_safety_factor")
    all_modelled = factor_at is not None and all(r[factor_at].strip() for r in table.rows)
    missing = [c.name for c in spec.values() if c.name not in used
               and (c.need == "always" or (c.need == "loads" and not all_modelled))]
    if missing:
        raise ImportStopped("missing_column", f"{table.name} has no column for: {', '.join(missing)}. "
                            "Choose the column on this page, or add it to the file.", table.kind,
                            [{"row": 1, "column": m, "value": "not found"} for m in missing])
    out, bad = [], []
    for n, cells in enumerate(table.rows, start=2):
        row = {"row": n}
        modelled = factor_at is not None and bool(cells[factor_at].strip())
        for c in spec.values():
            text = cells[used[c.name]].strip() if c.name in used else ""
            if not text:
                row[c.name] = c.default
                if c.need == "always" and c.name != "pole_ref" or (c.need == "loads" and not modelled):
                    bad.append({"row": n, "column": c.name, "value": "blank"})
                continue
            try:
                value = {"text": str, "number": _number, "date": _date}[c.kind](text)
            except ValueError:
                bad.append({"row": n, "column": c.name, "value": text[:60]})
                continue
            if c.low is not None and not c.low <= value <= c.high:
                bad.append({"row": n, "column": c.name, "value": f"{text[:40]} (expected {c.low:g} to {c.high:g})"})
            row[c.name] = value if c.kind != "text" else value[:120]
        out.append(row)
    _stop_rows(table.kind, table.name, "a value is missing or cannot be read", bad)
    return out


def _duplicates(rows: list[dict], column: str, clean, kind: str, name: str, what: str) -> None:
    seen = defaultdict(list)
    for r in rows:
        seen[clean(r[column])].append(r)
    twice = [group for group in seen.values() if len(group) > 1]
    if twice:
        bad = [{"row": r["row"], "column": column, "value": r[column]} for g in twice for r in g]
        few = ", ".join(f"{g[0][column]} (rows {', '.join(str(r['row']) for r in g[:4])})" for g in twice[:4])
        more = f" and {len(twice) - 4} more" if len(twice) > 4 else ""
        raise ImportStopped("duplicates", f"{name}: {what} {few}{more}. Keep one row for each, then load again.",
                            kind, bad)


def poles(table: Table, mapping: dict[str, str], centimetres: bool = False) -> list[dict]:
    rows = convert(table, mapping)
    _duplicates(rows, "pole_id", key, "poles", table.name, "the same pole is listed twice:")
    bad = []
    for r in rows:
        r["construction_grade"] = str(r["construction_grade"]).upper()
        if r["construction_grade"] not in rules.NEW_FACTOR:
            bad.append({"row": r["row"], "column": "construction_grade", "value": r["construction_grade"]})
        for name in ("groundline_circumference", "remaining_shell", "span", "line_angle", "conductor_tension",
                     "cable_diameter"):
            source = (r[f"{name}_source"] or "").lower()
            if source not in SOURCES:
                bad.append({"row": r["row"], "column": f"{name}_source", "value": source})
            r[f"{name}_source"] = SOURCES.get(source, "assumed")
        if r["species"] is not None:
            r["species"] = r["species"].lower().replace("-", " ")
        if r["pole_class"] is not None:
            r["pole_class"] = re.sub(r"\.0$", "", r["pole_class"])
        r["equipment_face"] = r["equipment_face"].lower()
        if r["equipment_face"] not in ("round", "flat"):
            bad.append({"row": r["row"], "column": "equipment_face", "value": r["equipment_face"]})
        if r["model_safety_factor"] is not None:
            continue
        if r["species"] not in rules.FIBRE_PSI:
            bad.append({"row": r["row"], "column": "species", "value": r["species"]})
        elif r["pole_class"] not in rules.TOP_CIRC_IN:
            bad.append({"row": r["row"], "column": "pole_class", "value": r["pole_class"]})
        elif (r["groundline_circumference_source"] == "assumed" or not r["groundline_circumference_in"]) and \
                rules.new_circumference(r["species"], r["length_ft"], r["pole_class"]) is None:
            bad.append({"row": r["row"], "column": "groundline_circumference_in",
                        "value": f"needed: the class table has no class {r['pole_class']} pole of {r['length_ft']:g} ft"})
    _stop_rows("poles", table.name, "a value is not one the check knows", bad)
    _units(table.name, rows, centimetres)
    return rows


def _units(name: str, rows: list[dict], centimetres: bool) -> None:
    flagged = []
    for r in rows:
        value = r["groundline_circumference_in"]
        if not value or r["species"] not in rules.FIBRE_PSI or r["pole_class"] not in rules.TOP_CIRC_IN \
                or not r["length_ft"]:
            continue
        new = rules.new_circumference(r["species"], r["length_ft"], r["pole_class"]) or 40
        if value > UNIT_RATIO * new:
            flagged.append(r)
    if not flagged:
        return
    if centimetres:
        for r in flagged:
            r["groundline_circumference_in"] = round(r["groundline_circumference_in"] / CM_PER_INCH, 2)
        _units(name, rows, False)
        return
    middle = median(r["groundline_circumference_in"] for r in flagged)
    raise ImportStopped(
        "centimetres", f"{name}: {len(flagged)} of {len(rows)} poles have a circumference that is too large for their "
        f"class in inches (middle value {middle:.0f}). It looks like centimetres.", "poles",
        [{"row": r["row"], "column": "groundline_circumference_in", "value": f"{r['groundline_circumference_in']:g}"}
         for r in flagged], fix="centimetres")


def plan(table: Table, mapping: dict[str, str]) -> list[dict]:
    rows = convert(table, mapping)
    _duplicates(rows, "pole_id", key, "plan", table.name, "the same pole is planned twice:")
    return rows


def orders(table: Table, mapping: dict[str, str]) -> list[dict]:
    rows = convert(table, mapping)
    _duplicates(rows, "order_id", str, "orders", table.name, "the same order number is used twice:")
    bad = []
    for r in rows:
        r["pole_ref"] = r["pole_ref"] or ""
        state = STATES.get(r["state"].lower())
        if not state:
            bad.append({"row": r["row"], "column": "state", "value": r["state"]})
            continue
        r["state"] = state
        r["order_type"] = "reinforce" if r["order_type"].lower().startswith("reinf") else "replace"
        if state != "open" and not r["changed_date"]:
            bad.append({"row": r["row"], "column": "changed_date", "value": f"blank, but the order is {state}"})
        if state == "moved" and not (r["due_date"] and r["new_date"]):
            bad.append({"row": r["row"], "column": "new_date", "value": "a moved order needs due_date and new_date"})
    _stop_rows("orders", table.name, "a value is not one the review knows", bad)
    return rows


def template(kind: str) -> str:
    return ",".join(c.name for c in FILES[kind]) + "\n"
