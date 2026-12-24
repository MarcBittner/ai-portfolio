"""Tables pasted from a spreadsheet, and back. Every problem is reported with its table and row."""
import csv
import io
import re

from pydantic import ValidationError

from .model import USES, Agreement, Workbook, problems

COLUMNS = {
    "Team": ["role", "people", "weekly cost"],
    "Groundwork": ["id", "groundwork", "role", "weeks", "after", "in progress"],
    "Requests": ["id", "request", "sponsor", "value per month", "contract value", "needed by week", "groundwork", "data",
                 "build", "care decision"],
}
REQUIRED = {"Team": ["role", "people"], "Groundwork": ["id", "groundwork", "role", "weeks"],
            "Requests": ["request", "value per month", "build"]}
YES = {"yes", "y", "true", "1", "x"}


class Table:
    def __init__(self, name: str, text: str, errors: list[str]):
        self.name, self.errors, self.rows = name, errors, []
        text = text.lstrip("\ufeff").strip("\r\n")
        lines = text.splitlines()
        if not lines:
            if name != "Groundwork":
                errors.append(f"{name} is empty.")
            return
        rows = list(csv.reader(io.StringIO(text), delimiter="\t" if "\t" in lines[0] else ","))
        head = [h.strip().lower() for h in rows[0]]
        if missing := [c for c in REQUIRED[name] if c not in head]:
            errors.append(f"{name} has no column {' or '.join(missing)}. It needs: {', '.join(COLUMNS[name])}.")
            return
        for n, cells in enumerate(rows[1:], 2):
            if any(c.strip() for c in cells):
                self.rows.append((n, dict(zip(head, (c.strip() for c in cells)))))

    def fail(self, row: int, message: str) -> None:
        self.errors.append(f"{self.name} row {row}: {message}")

    def number(self, row: int, cells: dict, column: str, default: int | None = None) -> int | None:
        raw = cells.get(column, "")
        if not raw:
            if default is None and column in REQUIRED[self.name]:
                self.fail(row, f"{column} is empty.")
            return default
        if not re.fullmatch(r"\$?\d[\d,]*(\.0+)?", raw):
            self.fail(row, f"{column} should be a whole number, not \"{raw[:30]}\".")
            return default
        return int(float(raw.replace("$", "").replace(",", "")))


def split(raw: str) -> list[str]:
    return [p.strip() for p in raw.split(";") if p.strip()]


def from_sheets(team: str, groundwork: str, requests: str, agreements: list[Agreement],
                settings: dict) -> tuple[Workbook | None, list[str], list[str]]:
    errors: list[str] = []
    notes: list[str] = []
    book: dict = {"team": [], "groundwork": [], "requests": [], "settings": settings}
    t = Table("Team", team, errors)
    for n, c in t.rows:
        book["team"].append({"role": c["role"], "people": t.number(n, c, "people"),
                             "weekly_cost": t.number(n, c, "weekly cost", 0)})
    t = Table("Groundwork", groundwork, errors)
    for n, c in t.rows:
        book["groundwork"].append({"id": c["id"], "name": c["groundwork"], "role": c["role"], "weeks": t.number(n, c, "weeks"),
                                   "after": split(c.get("after", "")), "in_progress": c.get("in progress", "").lower() in YES})
    t = Table("Requests", requests, errors)
    deals = {a.name.lower(): a for a in agreements}
    for i, (n, c) in enumerate(t.rows, 1):
        data, build = [], []
        for part in split(c.get("data", "")):
            name, _, use = (p.strip() for p in part.rpartition("="))
            if use.lower() not in USES or not name:
                t.fail(n, f"data should look like \"Paid claims = train\", with {', '.join(USES)}. Found \"{part[:50]}\".")
                continue
            if name.lower() not in deals:
                deals[name.lower()] = Agreement(id=name[:60], name=name[:80])
                notes.append(f"{name} has no agreement text yet, so every use of it is planned as a new amendment.")
            data.append({"agreement": deals[name.lower()].id, "use": use.lower()})
        for part in split(c["build"]):
            if m := re.fullmatch(r"(.+?)\s+(\d{1,2})", part):
                build.append({"role": m[1], "weeks": int(m[2])})
            else:
                t.fail(n, f"build should look like \"ML engineer 4\". Found \"{part[:50]}\".")
        book["requests"].append({
            "id": c.get("id") or f"R{i}", "name": c["request"], "sponsor": c.get("sponsor", ""),
            "monthly_value": t.number(n, c, "value per month"), "contract_value": t.number(n, c, "contract value", 0),
            "needed_by": t.number(n, c, "needed by week"), "groundwork": split(c.get("groundwork", "")), "data": data,
            "build": build, "care_decision": c.get("care decision", "").lower() in YES})
    if errors:
        return None, errors, notes
    try:
        wb = Workbook.model_validate(book | {"agreements": [a.model_dump() for a in deals.values()]})
    except ValidationError as e:
        return None, plain(e), notes
    found = problems(wb)
    return (None if found else wb), found, notes


def plain(e: ValidationError) -> list[str]:
    out = []
    for item in e.errors():
        where = " ".join(str(x + 1) if isinstance(x, int) else str(x).replace("_", " ") for x in item["loc"])
        out.append(f"{where[:1].upper()}{where[1:]}: {item['msg']}.")
    return out[:20]


def to_sheets(wb: Workbook) -> dict[str, str]:
    names = {a.id: a.name for a in wb.agreements}
    rows = {
        "Team": [[r.role, r.people, r.weekly_cost] for r in wb.team],
        "Groundwork": [[g.id, g.name, g.role, g.weeks, "; ".join(g.after), "yes" if g.in_progress else ""]
                       for g in wb.groundwork],
        "Requests": [[r.id, r.name, r.sponsor, r.monthly_value, r.contract_value or "", r.needed_by or "",
                      "; ".join(r.groundwork), "; ".join(f"{names[d.agreement]} = {d.use}" for d in r.data),
                      "; ".join(f"{s.role} {s.weeks}" for s in r.build), "yes" if r.care_decision else ""]
                     for r in wb.requests]}
    out = {}
    for name, lines in rows.items():
        buf = io.StringIO()
        csv.writer(buf, lineterminator="\n").writerows([COLUMNS[name], *lines])
        out[name.lower()] = buf.getvalue()
    return out
