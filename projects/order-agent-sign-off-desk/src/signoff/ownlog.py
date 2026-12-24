"""A replay log of any other agent, as CSV: one line for each past case."""
import csv
import io

from .line import Row
from .reader import number

COLUMNS = ["case", "month", "minutes", "value", "wrong", "stopped_by"]
MAX_ROWS, MAX_CHECKS = 5000, 20
YES, NO = {"yes", "y", "true", "1", "x"}, {"no", "n", "false", "0", ""}


class BadLog(ValueError):
    pass


def parse(text: str) -> tuple[list[Row], list[str]]:
    text = text.lstrip("\ufeff").strip()
    if not text:
        raise BadLog("The log is empty.")
    head = text.split("\n", 1)[0]
    delimiter = max(",;\t", key=head.count)
    reader = csv.reader(io.StringIO(text), delimiter=delimiter)
    try:
        header = [h.strip().lower() for h in next(reader)]
        body = list(reader)
    except csv.Error as e:
        raise BadLog(f"This is not a CSV file: {e}.") from e
    if lacking := [c for c in COLUMNS if c not in header]:
        raise BadLog(f"The first line must name the columns {', '.join(COLUMNS)}. Not there: {', '.join(lacking)}.")
    if len(body) > MAX_ROWS:
        raise BadLog(f"The log has {len(body):,} lines. At most {MAX_ROWS:,} fit.")
    rows, faults, seen, checks = [], [], set(), []
    for n, cells in enumerate(body, 2):
        if not any(c.strip() for c in cells):
            continue
        d = dict(zip(header, (c.strip() for c in cells), strict=False))
        name, month, wrong = d.get("case", ""), d.get("month", ""), d.get("wrong", "").lower()
        minutes, value = number(d.get("minutes", "")), number(d.get("value", ""))
        if not name or name in seen:
            faults.append(f"line {n}: case {name or '(empty)'} {'is there twice' if name else 'needs a name'}")
        elif not month:
            faults.append(f"line {n}: month is empty")
        elif minutes is None or value is None or "-" in d["minutes"] + d["value"]:
            faults.append(f"line {n}: minutes and value must be numbers of 0 or more")
        elif wrong not in YES | NO:
            faults.append(f"line {n}: wrong must be yes or no, not {wrong[:30]}")
        else:
            stops = [s.strip()[:80] for s in d.get("stopped_by", "").split("|" if delimiter == ";" else ";") if s.strip()]
            checks += [s for s in stops if s not in checks]
            rows.append(Row(name[:60], month[:30], minutes, value, wrong in YES, frozenset(stops), note=d.get("note", "")[:200]))
        seen.add(name)
    if faults:
        more = f" and {len(faults) - 5} more" if len(faults) > 5 else ""
        raise BadLog("Not read. " + "; ".join(faults[:5]) + more + ".")
    if not rows:
        raise BadLog("The log has a first line but no cases.")
    if len(checks) > MAX_CHECKS:
        raise BadLog(f"The log names {len(checks)} checks. At most {MAX_CHECKS} fit.")
    return rows, sorted(checks)


def write(rows: list[Row], names: dict[str, str], months: dict[str, str]) -> str:
    out = io.StringIO()
    w = csv.writer(out, lineterminator="\n")
    w.writerow([*COLUMNS, "note"])
    for r in rows:
        stops = "; ".join(names[s] for s in names if s in r.stops)
        w.writerow([r.id, months.get(r.period, r.period), f"{r.minutes:g}", f"{r.value:g}", "yes" if r.wrong else "no", stops, r.note])
    return out.getvalue()
