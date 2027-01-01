"""The roadmap as three tables a manager can paste from a spreadsheet, with faults named by line."""
import csv
import io

from pydantic import ValidationError

from .plan import Plan

ROADMAP = ["item", "kind", "release", "miss_cost_k", "protected", "paused", "ai", "step", "owner", "days_left"]
TEAM = ["person", "craft", "days_a_week", "support_days", "away_days", "can"]
HISTORY = ["step", "ai", "planned_days", "actual_days"]
LINES = 1000
FREEZES = "The release freezes must be whole weeks from 1 to 26, the second after the first."


class BadTable(ValueError):
    pass


def _rows(text: str, columns: list[str], table: str):
    text = text.lstrip("\ufeff").strip("\r\n ")
    if not text:
        raise BadTable(f"{table}: the table is empty.")
    first = text.split("\n", 1)[0]
    mark = next((m for m in ("\t", ";") if m in first and "," not in first), ",")
    reader = csv.reader(io.StringIO(text), delimiter=mark)
    try:
        head = [h.strip().lower() for h in next(reader)]
        missing = [c for c in columns if c not in head]
        if missing:
            raise BadTable(f"{table}, line 1: the column {missing[0]} is missing. The columns are: {', '.join(columns)}.")
        for cells in reader:
            line = reader.line_num
            if not any(c.strip() for c in cells):
                continue
            if line > LINES + 1:
                raise BadTable(f"{table}: more than {LINES} lines.")
            if len(cells) != len(head):
                raise BadTable(f"{table}, line {line}: {len(cells)} cells, but the first line names {len(head)}.")
            yield line, dict(zip(head, (c.strip() for c in cells), strict=True))
    except csv.Error as e:
        raise BadTable(f"{table}: the table cannot be read ({e}).") from None


def _yes(row: dict, key: str, where: str) -> bool:
    value = row[key].lower()
    if value not in ("yes", "no"):
        raise BadTable(f'{where}: {key} must be yes or no, not "{row[key][:30]}".')
    return value == "yes"


def _number(row: dict, key: str, where: str, low: float, high: float, whole=False) -> float:
    try:
        value = int(row[key]) if whole else float(row[key])
    except ValueError:
        raise BadTable(f'{where}: {key} must be a {"whole " if whole else ""}number, not "{row[key][:30]}".') from None
    if not low <= value <= high:
        raise BadTable(f"{where}: {key} must be from {low:g} to {high:g}.")
    return value


def _word(row: dict, key: str, where: str, most: int) -> str:
    if not row[key] or len(row[key]) > most:
        raise BadTable(f"{where}: {key} needs 1 to {most} characters.")
    return row[key]


def read(roadmap: str, team: str, history: str, freezes: list[int]) -> Plan:
    people = []
    for line, row in _rows(team, TEAM, "Team"):
        at = f"Team, line {line}"
        can = [c.strip() for c in row["can"].split("|" if "|" in row["can"] else ";") if c.strip()]
        people.append({"name": _word(row, "person", at, 30), "craft": _word(row, "craft", at, 30), "can": can,
                       "days": _number(row, "days_a_week", at, 0, 5), "support": _number(row, "support_days", at, 0, 5),
                       "away": _number(row, "away_days", at, 0, 60, whole=True)})
    items: dict[str, dict] = {}
    for line, row in _rows(roadmap, ROADMAP, "Roadmap"):
        at = f"Roadmap, line {line}"
        name = _word(row, "item", at, 60)
        facts = {"name": name, "kind": _word(row, "kind", at, 30), "release": _number(row, "release", at, 1, 2, whole=True),
                 "cost": _number(row, "miss_cost_k", at, 0, 100_000), "keep": _yes(row, "protected", at),
                 "paused": _yes(row, "paused", at), "ai": _yes(row, "ai", at)}
        item = items.setdefault(name, facts | {"steps": []})
        differs = next((k for k in facts if item[k] != facts[k]), None)
        if differs:
            column = {"cost": "miss_cost_k", "keep": "protected"}.get(differs, differs)
            raise BadTable(f'{at}: {column} is not the same as on the first line of "{name}".')
        item["steps"].append({"kind": _word(row, "step", at, 30), "owner": _word(row, "owner", at, 30),
                              "days": _number(row, "days_left", at, 0, 60)})
    done = []
    if history.strip():
        for line, row in _rows(history, HISTORY, "Finished work"):
            at = f"Finished work, line {line}"
            done.append({"step": _word(row, "step", at, 30), "ai": _yes(row, "ai", at),
                         "planned": _number(row, "planned_days", at, 0.01, 200),
                         "actual": _number(row, "actual_days", at, 0.01, 400)})
    try:
        return Plan.model_validate({"freezes": freezes, "people": people, "items": list(items.values()), "history": done})
    except ValidationError as e:
        raise BadTable(in_words(e)) from None


def in_words(e: ValidationError) -> str:
    """One readable sentence for the first fault of a plan."""
    first = e.errors()[0]
    if first["type"] == "value_error":
        return first["msg"].removeprefix("Value error, ")
    where = {"items": "Roadmap", "people": "Team", "history": "Finished work", "steps": "Roadmap"}
    if "freezes" in first["loc"]:
        return FREEZES
    part = next((where[p] for p in first["loc"] if p in where), "The roadmap")
    limits = {"too_long": "has more entries than this demo takes (20 items, 8 steps an item, 20 people)",
              "too_short": "has no entries"}
    return f"{part} {limits.get(first['type'], 'has a value that cannot be used: ' + first['msg'].lower())}."


def write(plan: Plan) -> dict:
    yes = {True: "yes", False: "no"}
    return {
        "roadmap": _text(ROADMAP, ([i.name, i.kind, i.release, f"{i.cost:g}", yes[i.keep], yes[i.paused], yes[i.ai],
                                    s.kind, s.owner, f"{s.days:g}"] for i in plan.items for s in i.steps)),
        "team": _text(TEAM, ([p.name, p.craft, f"{p.days:g}", f"{p.support:g}", p.away, "; ".join(p.can)]
                             for p in plan.people)),
        "history": _text(HISTORY, ([d.step, yes[d.ai], f"{d.planned:g}", f"{d.actual:g}"] for d in plan.history)),
    }


def _text(head: list[str], rows) -> str:
    out = io.StringIO()
    w = csv.writer(out, lineterminator="\n")
    w.writerow(head)
    w.writerows(rows)
    return out.getvalue()
