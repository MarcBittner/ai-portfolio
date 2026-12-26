"""The agenda as one table that can be pasted from a spreadsheet: a row for each ask, comma or tab separated."""
import csv
import io
import re

from pydantic import ValidationError

from .model import MAX_ASKS, Ask, Process, SheetError, one_agenda

COLUMNS = ["id", "name", "pillar", "sponsor", "owner", "stage", "evidence", "process", "process_hours",
           "process_rate", "capability", "saving_pct", "adoption_pct", "cash_pct", "other_cash", "cash_source",
           "claimed", "run_cost", "cost", "security", "data", "ai", "legal", "needs", "must_do", "exit_date"]
NUMBERS = {"process_hours", "process_rate", "saving_pct", "adoption_pct", "cash_pct", "other_cash", "claimed",
           "run_cost", "cost", "security", "data", "ai", "legal"}
REQUIRED = ["id", "name", "stage", "evidence"]
SHOWN = 12


def write_sheet(asks: list[Ask], processes: list[Process]) -> str:
    known = {p.name: p for p in processes}
    out = io.StringIO()
    w = csv.writer(out, lineterminator="\n")
    w.writerow(COLUMNS)
    for a in asks:
        p = known.get(a.process)
        row = a.model_dump(mode="json") | {"needs": " ".join(a.needs), "process_hours": p.hours if p else "",
                                           "process_rate": p.rate if p else ""}
        w.writerow([f"{v:.10g}" if isinstance(v := row[c], float) else "" if v is None else v for c in COLUMNS])
    return out.getvalue()


def explain(error: ValidationError) -> list[tuple[str, str]]:
    out = []
    for e in error.errors():
        given = e.get("input")
        msg = e["msg"].removeprefix("Value error, ")
        if isinstance(given, str | int | float) and str(given) != "":
            msg = f'"{str(given)[:40]}": {msg[0].lower()}{msg[1:]}'
        out.append((".".join(str(x) for x in e["loc"]), msg))
    return out


def read_sheet(text: str) -> tuple[list[Ask], list[Process]]:
    if not text.strip():
        raise SheetError(["The box is empty. Paste a header line and one line for each ask."])
    head = text.strip().split("\n", 1)[0]
    try:
        rows = list(csv.reader(io.StringIO(text.strip()), delimiter="\t" if "\t" in head else ","))
    except csv.Error as e:
        raise SheetError([f"This is not a table: {e}."]) from e
    columns = [re.sub(r"\W+", "_", c.strip().lower()) for c in rows[0]]
    problems = [f"The first line has no column {c}." for c in REQUIRED if c not in columns]
    problems += [f"The first line has a column {c[:40]} that is not known." for c in columns if c not in COLUMNS]
    problems += [f"The first line has the column {c} twice." for c in COLUMNS if columns.count(c) > 1]
    if problems:
        raise SheetError(problems[:SHOWN])
    body = [(n, r) for n, r in enumerate(rows[1:], 2) if any(c.strip() for c in r)]
    if not body:
        raise SheetError(["There is a header line but no asks below it."])
    if len(body) > MAX_ASKS:
        raise SheetError([f"There are {len(body)} asks. One agenda holds at most {MAX_ASKS}."])

    asks: list[Ask] = []
    processes: dict[str, Process] = {}
    for n, cells in body:
        if len(cells) > len(columns):
            problems.append(f"Line {n} has {len(cells)} cells for {len(columns)} columns.")
            continue
        row = {c: v.strip() for c, v in zip(columns, cells, strict=False) if v.strip()}
        bad = False
        for c in NUMBERS & row.keys():
            plain = re.sub(r"[$,%\s]", "", row[c])
            if not re.fullmatch(r"\d+(\.\d+)?", plain):
                problems.append(f'Line {n}, {c}: "{row[c][:40]}" is not a number of zero or more.')
                bad = True
            else:
                row[c] = plain
        if bad:
            continue
        hours, rate = row.pop("process_hours", None), row.pop("process_rate", None)
        row["needs"] = [x for x in re.split(r"[\s;,]+", row.get("needs", "")) if x]
        try:
            ask = Ask.model_validate(row)
        except ValidationError as e:
            problems += [f"Line {n}, {where}: {msg}." if where else f"Line {n}: {msg}." for where, msg in explain(e)]
            continue
        if any(a.id == ask.id for a in asks):
            problems.append(f"Line {n}: id {ask.id} is used twice.")
            continue
        asks.append(ask)
        if ask.process and hours is not None and rate is not None:
            try:
                p = Process(name=ask.process, hours=hours, rate=rate)
            except ValidationError as e:
                problems += [f"Line {n}, process_{where}: {msg}." for where, msg in explain(e)]
                continue
            seen = processes.setdefault(p.name, p)
            if seen != p:
                problems.append(f"Line {n}: {p.name} has {seen.hours:g} hours at ${seen.rate:g} on an earlier line "
                                f"and {p.hours:g} at ${p.rate:g} here.")
    if problems:
        raise SheetError(problems[:SHOWN])
    one_agenda(asks, list(processes.values()))
    return asks, list(processes.values())
