"""Reads the pilot log and the client's own volumes, and names each fault by table and line."""
import csv
import io
import math
from dataclasses import dataclass


@dataclass(frozen=True)
class Case:
    id: str
    kind: str
    design: str
    confidence: float
    right: bool
    cost: float


@dataclass(frozen=True)
class Kind:
    name: str
    monthly: float
    minutes: float
    wrong_cost: float


COLUMNS = {
    "kinds": ["kind", "cases_per_month", "minutes_by_hand", "cost_of_a_mistake"],
    "log": ["case", "kind", "design", "confidence", "right", "run_cost"],
}
MOST = {"kinds": 8, "log": 6000}
MOST_DESIGNS = 5
LONGEST = 60


def _number(value: str, name: str, low: float, high: float) -> float:
    try:
        n = float(value)
    except ValueError:
        raise ValueError(f"{name} must be a number, not \"{value}\"") from None
    if not math.isfinite(n) or not low <= n <= high:
        raise ValueError(f"{name} must be from {low:g} to {high:g}, not {value}")
    return n


def _filled(value: str, name: str) -> str:
    if not value:
        raise ValueError(f"{name} is empty")
    return value


def _kind(r: dict[str, str]) -> Kind:
    return Kind(_filled(r["kind"], "kind"), _number(r["cases_per_month"], "cases_per_month", 0, 1e7),
                _number(r["minutes_by_hand"], "minutes_by_hand", 0, 10_000), _number(r["cost_of_a_mistake"], "cost_of_a_mistake", 0, 1e7))


def _case(r: dict[str, str], kinds: set[str]) -> Case:
    if r["kind"] not in kinds:
        raise ValueError(f"{r['kind'] or 'an empty kind'} is not in the client's volumes")
    if r["right"].lower() not in ("yes", "no"):
        raise ValueError(f"right must be yes or no, not \"{r['right']}\"")
    return Case(_filled(r["case"], "case"), r["kind"], _filled(r["design"], "design"), _number(r["confidence"], "confidence", 0, 1),
                r["right"].lower() == "yes", _number(r["run_cost"], "run_cost", 0, 10_000))


def _rows(table: str, text: str) -> tuple[list[tuple[int, dict[str, str]]], list[dict]]:
    text = text.lstrip("\ufeff")
    reader = csv.reader(io.StringIO(text), delimiter="\t" if "\t" in text.split("\n", 1)[0] else ",")
    rows: list[tuple[int, dict[str, str]]] = []
    faults: list[dict] = []
    names: list[str] = []

    def fault(line: int, says: str) -> None:
        faults.append({"table": table, "line": line, "text": says})

    while True:
        try:
            cells = [c.strip() for c in next(reader)]
        except StopIteration:
            break
        except csv.Error:
            fault(reader.line_num, "this line cannot be read as CSV")
            break
        if not any(cells):
            continue
        if not names:
            names = [c.lower() for c in cells]
            if gone := [c for c in COLUMNS[table] if c not in names]:
                fault(1, f"the column {gone[0]} is missing")
                return [], faults
        elif len(rows) == MOST[table]:
            fault(reader.line_num, f"this table may have {MOST[table]} lines")
            break
        elif len(cells) != len(names):
            fault(reader.line_num, f"this line has {len(cells)} values and the first line names {len(names)}")
        elif long := next((c for c in cells if len(c) > LONGEST), None):
            fault(reader.line_num, f"\"{long[:30]}...\" is too long")
        else:
            rows.append((reader.line_num, dict(zip(names, cells, strict=True))))
    if not rows and not faults:
        fault(1, "this table is empty")
    return rows, faults


def read(kinds_text: str, log_text: str) -> tuple[list[Kind], list[Case], list[dict]]:
    rows, faults = _rows("kinds", kinds_text)
    kinds: list[Kind] = []
    for line, r in rows:
        try:
            k = _kind(r)
            if k.name in {x.name for x in kinds}:
                raise ValueError(f"{k.name} is there twice")
            kinds.append(k)
        except ValueError as e:
            faults.append({"table": "kinds", "line": line, "text": str(e)})
    if not faults and not sum(k.monthly for k in kinds):
        faults.append({"table": "kinds", "line": 2, "text": "cases_per_month is zero for each kind"})
    if faults:
        return [], [], faults[:20]
    names, cases, seen = {k.name for k in kinds}, [], set()
    rows, faults = _rows("log", log_text)
    for line, r in rows:
        try:
            c = _case(r, names)
            if (c.kind, c.id, c.design) in seen:
                raise ValueError(f"case {c.id} is there twice for {c.design}")
            seen.add((c.kind, c.id, c.design))
            cases.append(c)
        except ValueError as e:
            faults.append({"table": "log", "line": line, "text": str(e)})
    if not faults and len({c.design for c in cases}) > MOST_DESIGNS:
        faults.append({"table": "log", "line": 2, "text": f"this desk compares up to {MOST_DESIGNS} designs"})
    return kinds, cases, faults[:20]
