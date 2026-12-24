"""The plan as two sheets that paste straight from a spreadsheet, and back."""
import csv
import io
import re
from datetime import date

from pydantic import ValidationError

from benchdesk.models import Engagement, Engineer, Package, Plan, Rules

BENCH = ["name", "city", "utc_offset", "hours", "out_weeks", "lead", "learning"]
JOB = ["customer", "title", "status", "kind", "date_type", "due", "notice_days", "miss_cost", "value", "utc_offset",
       "requested_by", "requested_owner", "place", "queue_date"]
WORK = [*JOB, "package", "skill", "hours", "owner", "started", "customer_facing", "after"]
WORK_NEEDED = ["customer", "title", "status", "kind", "date_type", "due", "package", "skill", "hours"]
NUMBERS = {"utc_offset", "hours", "notice_days", "miss_cost", "value"}
LISTS = {"out_weeks", "lead", "learning", "after"}
FLAGS = {"started", "customer_facing"}


class SheetError(Exception):
    def __init__(self, problems: list[str]):
        super().__init__("\n".join(problems[:8]))


def _rows(text: str, sheet: str, columns: list[str], needed: list[str]) -> list[tuple[int, dict]]:
    text = text.strip("\ufeff\r\n ")
    if not text:
        raise SheetError([f"The {sheet} sheet is empty"])
    first = text.splitlines()[0]
    reader = csv.reader(io.StringIO(text), delimiter="\t" if "\t" in first else ",")
    head = [h.strip().lower() for h in next(reader)]
    lost = [c for c in needed if c not in head]
    odd = [h for h in head if h not in columns]
    if lost or odd:
        raise SheetError([f"{sheet}: column '{c}' is missing" for c in lost]
                         + [f"{sheet}: column '{c}' is not known" for c in odd])
    out, problems = [], []
    try:
        for cells in reader:
            line = reader.line_num
            if not any(c.strip() for c in cells):
                continue
            if len(cells) > len(head):
                problems.append(f"{sheet} line {line}: {len(cells)} cells for {len(head)} columns")
                continue
            row: dict = {}
            for h, raw in zip(head, cells, strict=False):
                v = raw.strip()
                if h in LISTS:
                    row[h] = [x.strip() for x in v.split(";") if x.strip()]
                elif not v:
                    continue
                elif h in NUMBERS:
                    try:
                        row[h] = float(v.replace(",", "").replace("$", ""))
                    except ValueError:
                        problems.append(f"{sheet} line {line}: {h} '{v}' is not a number")
                elif h in FLAGS:
                    row[h] = v.lower() in ("yes", "true", "1", "y", "x")
                else:
                    row[h] = v
            problems += [f"{sheet} line {line}: {c} is empty" for c in needed
                         if c not in row and c not in NUMBERS or c in NUMBERS and not cells[head.index(c)].strip()]
            out.append((line, row))
    except (csv.Error, IndexError):
        problems.append(f"{sheet} line {reader.line_num}: cannot be read as a row")
    if problems:
        raise SheetError(problems)
    return out


def _say(where: str, e: ValidationError) -> list[str]:
    return [f"{where}: " + " ".join(filter(None, [".".join(str(x) for x in d["loc"]),
                                                  d["msg"].removeprefix("Value error, ")])) for d in e.errors()]


def read(start: date, rules: Rules, bench: str, work: str) -> Plan:
    problems: list[str] = []
    people = []
    for line, row in _rows(bench, "Bench", BENCH, ["name"]):
        try:
            people.append(Engineer(**row))
        except ValidationError as e:
            problems += _say(f"Bench line {line}", e)
    jobs: dict[tuple[str, str], tuple[int, dict, list[Package]]] = {}
    for line, row in _rows(work, "Work", WORK, WORK_NEEDED):
        job = {k: v for k, v in row.items() if k in JOB}
        name = (job["customer"], job["title"])
        at, first, packages = jobs.setdefault(name, (line, job, []))
        problems += [f"Work line {line}: {k} is '{v}' but line {at} says '{first.get(k, '')}'"
                     for k, v in job.items() if first.get(k) != v]
        try:
            packages.append(Package(name=row.pop("package"), **{k: v for k, v in row.items() if k not in JOB}))
        except ValidationError as e:
            problems += _say(f"Work line {line}", e)
    groups: dict[str, list[Engagement]] = {"committed": [], "ask": []}
    ids: set[str] = set()
    for (customer, title), (line, job, packages) in jobs.items():
        status = job.pop("status").lower()
        if status not in groups:
            problems.append(f"Work line {line}: status '{status}' must be committed or ask")
            continue
        if not packages:
            continue
        stem = re.sub(r"[^a-z0-9]+", "-", f"{customer} {title}".lower()).strip("-")[:50] or "work"
        id_ = next(i for n in range(1, 200) if (i := stem if n == 1 else f"{stem}-{n}") not in ids)
        ids.add(id_)
        try:
            groups[status].append(Engagement(id=id_, packages=packages, **job))
        except ValidationError as e:
            problems += _say(f"Work line {line}", e)
    if problems:
        raise SheetError(problems)
    try:
        return Plan(start=start, rules=rules, engineers=people, committed=groups["committed"], asks=groups["ask"])
    except ValidationError as e:
        raise SheetError(_say("Plan", e)) from e


def _cell(v) -> str:
    if isinstance(v, bool):
        return "yes" if v else ""
    if isinstance(v, list):
        return "; ".join(str(x) for x in v)
    if isinstance(v, float) and v == int(v):
        return str(int(v))
    return "" if v is None else str(v)


def write(plan: Plan) -> dict[str, str]:
    bench, work = io.StringIO(), io.StringIO()
    b, w = csv.writer(bench, lineterminator="\n"), csv.writer(work, lineterminator="\n")
    b.writerow(BENCH)
    for e in plan.engineers:
        b.writerow([_cell(getattr(e, c)) for c in BENCH])
    w.writerow(WORK)
    for status, groups in (("committed", plan.committed), ("ask", plan.asks)):
        for g in groups:
            job = [status if c == "status" else _cell(getattr(g, c)) for c in JOB]
            for p in g.packages:
                cells = ["name" if c == "package" else c for c in WORK[len(JOB):]]
                w.writerow([*job, *[_cell(getattr(p, c)) for c in cells]])
    return {"bench": bench.getvalue(), "work": work.getvalue()}
