"""The two tool lists as one CSV, in and out."""
import csv
import io
import re
from datetime import date, datetime

from pydantic import ValidationError

from .model import PlanError, System, Workspace
from .usage import rows_of

REQUIRED = ("name", "side", "function", "annual_cost", "contract_end", "notice_days", "seats", "mfa", "patient_data",
            "baa", "move_hours")
OPTIONAL = {"term_months": "12", "clinics": "0", "records": "0", "records_archived": "0", "wait_days": "0", "needs": "",
            "repoint_hours": "0", "status": "live", "notice": "none", "bridge_months": "0",
            "repoint_early": "no"}
FLAGS = {"mfa", "patient_data", "baa", "repoint_early"}
TEXT = {"name", "side", "function", "needs", "status", "notice"}
YES, NO = {"yes", "y", "true", "1"}, {"no", "n", "false", "0"}


def _day(v: str) -> date:
    for form in ("%Y-%m-%d", "%m/%d/%Y"):
        try:
            return datetime.strptime(v, form).date()
        except ValueError:
            continue
    raise ValueError(f"'{v}' is not a date like 2026-03-31 or 3/31/2026")


def _value(column: str, v: str, ws: Workspace):
    if column == "contract_end":
        return _day(v)
    if column in FLAGS:
        if v.lower() in YES | NO:
            return v.lower() in YES
        raise ValueError(f"{column} must be yes or no, not '{v}'")
    if column == "side":
        sides = {"a": "A", "b": "B", ws.name_a.lower(): "A", ws.name_b.lower(): "B"}
        if v.lower() not in sides:
            raise ValueError(f"side must be {ws.name_a} or {ws.name_b}, not '{v}'")
        return sides[v.lower()]
    if column in TEXT:
        return v.lower() if column in ("status", "notice") else v
    number = v.replace("$", "").replace(",", "").strip()
    if not re.fullmatch(r"\d{1,12}(\.\d+)?", number):
        raise ValueError(f"{column} must be a number, not '{v}'")
    return round(float(number))


def slug(name: str, taken: set[str]) -> str:
    base = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:34] or "system"
    out, n = base, 2
    while out in taken:
        out, n = f"{base}-{n}", n + 1
    return out


def read(ws: Workspace, text: str) -> Workspace:
    rows = rows_of(text, REQUIRED, "tool list")
    known = {s.name.lower(): s.id for s in ws.systems}
    systems, problems, taken, lines = [], [], set(known.values()), {}
    for line, r in rows:
        s = {}
        for c in [*REQUIRED, *OPTIONAL]:
            raw = r.get(c) or OPTIONAL.get(c, "")
            if c in REQUIRED and not raw:
                problems.append(f"Line {line}: {c} is empty")
                continue
            try:
                s[c] = _value(c, raw[:200], ws)
            except ValueError as e:
                problems.append(f"Line {line}: {e}")
        if s.get("name", "").lower() in lines:
            problems.append(f"Line {line}: {s['name']} is already on line {lines[s['name'].lower()]}")
        if s.get("name"):
            lines[s["name"].lower()] = line
            s["id"] = known.get(" ".join(s["name"].split()).lower()) or slug(s["name"], taken)
            taken.add(s["id"])
        systems.append((line, s))
    ids = {s["name"].lower(): s["id"] for _, s in systems if s.get("name")}
    made = []
    for line, s in systems:
        needs = [n.strip() for n in s.get("needs", "").split(";") if n.strip()]
        problems += [f"Line {line}: needs '{n}', which is not in the list" for n in needs if n.lower() not in ids]
        s["needs"] = [ids[n.lower()] for n in needs if n.lower() in ids]
        try:
            if not problems:
                made.append(System.model_validate(s))
        except ValidationError as e:
            problems += [f"Line {line}: {'.'.join(map(str, x['loc']))}: {x['msg']}" for x in e.errors()]
    if problems:
        more = f" and {len(problems) - 6} more" if len(problems) > 6 else ""
        raise PlanError("; ".join(problems[:6]) + more + ". Nothing was changed.")
    if not made:
        raise PlanError("The tool list has no systems below its first line.")
    data = ws.model_dump() | {"systems": [s.model_dump() for s in made], "sign_ins": None, "protect": []}
    kept = {s.id for s in made} | {"keep-all"}
    data["decisions"] = {f: d for f, d in ws.decisions.items() if d in kept}
    return Workspace.model_validate(data)


def write(ws: Workspace) -> str:
    out = io.StringIO()
    w = csv.writer(out, lineterminator="\n")
    columns = [*REQUIRED, *OPTIONAL]
    w.writerow(columns)
    names = {s.id: s.name for s in ws.systems}
    for s in ws.systems:
        row = s.model_dump()
        row["side"] = ws.name_a if s.side == "A" else ws.name_b
        row["needs"] = ";".join(names[n] for n in s.needs)
        cells = [("yes" if row[c] else "no") if c in FLAGS else str(row[c]) for c in columns]
        # A leading sign would run as a formula when the file is opened in a spreadsheet.
        w.writerow(["'" + c if c[:1] in "=+-@" and c else c for c in cells])
    return out.getvalue()
