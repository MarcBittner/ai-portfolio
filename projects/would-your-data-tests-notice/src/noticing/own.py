"""The same question for a visitor's own table: common mistakes planted in one CSV, judged on one figure."""
import csv
import io
import re
from datetime import date

from . import testfile
from .candidates import cost_order, draw, is_number
from .checks import State, Test, Wrong, check_names, q
from .suggest import offers, spend
from .warehouse import columns_of, connect, fill

MAX_BYTES, MAX_ROWS, MAX_COLUMNS = 400_000, 5_000, 30
TABLE = "my_table"


def _typed(values: list[str | None]) -> tuple[str, list]:
    """Text that starts with a zero stays text, because 007 and 7 are not the same county."""
    given = [v for v in values if v is not None]
    if given and all(re.fullmatch(r"-?(0|[1-9]\d{0,14})", v) for v in given):
        return "bigint", [None if v is None else int(v) for v in values]
    if given and all(re.fullmatch(r"-?(0|[1-9]\d{0,14})(\.\d{1,9})?", v) for v in given):
        return "double", [None if v is None else float(v) for v in values]
    if given and all(re.fullmatch(r"\d{4}-\d\d-\d\d", v) for v in given):
        try:
            return "date", [None if v is None else date.fromisoformat(v) for v in values]
        except ValueError:
            pass
    return "varchar", values


def read_csv(text: str) -> tuple[list[str], list[str], list[tuple]]:
    if len(text.encode()) > MAX_BYTES:
        raise Wrong("The table is larger than 400 kB. A part of it is enough.")
    text = text.lstrip("\ufeff").strip("\r\n")
    if "\0" in text:
        raise Wrong("This does not look like a CSV file.")
    first = text.split("\n", 1)[0]
    mark = max(",;\t", key=first.count)
    try:
        rows = [r for r in csv.reader(io.StringIO(text), delimiter=mark) if any(x.strip() for x in r)]
    except csv.Error:
        raise Wrong("This cannot be read as CSV. Check the quotes.") from None
    if len(rows) < 6:
        raise Wrong("Paste a header line and at least 5 rows.")
    names = [re.sub(r"\W+", "_", x.strip().lower()).strip("_") for x in rows[0]]
    if any(not n for n in names) or len(set(names)) < len(names):
        raise Wrong("Each column needs a name of its own in the first line.")
    if not 2 <= len(names) <= MAX_COLUMNS:
        raise Wrong(f"The table needs 2 to {MAX_COLUMNS} columns.")
    if len(rows) > MAX_ROWS + 1:
        raise Wrong(f"At most {MAX_ROWS:,} rows, please.")
    for i, r in enumerate(rows[1:], 2):
        if len(r) != len(names):
            raise Wrong(f"Row {i} has {len(r)} values, and the header has {len(names)}.")
    typed = [_typed([x.strip() or None for x in col]) for col in zip(*rows[1:], strict=True)]
    return names, [k for k, _ in typed], list(zip(*[v for _, v in typed], strict=True))


def guess(names: list[str], kinds: list[str], rows: list[tuple]) -> tuple[str | None, str | None]:
    """The figure is the last number column that is not a key; the group is the text column with the fewest repeated values."""
    figure = next((n for n, k in reversed(list(zip(names, kinds, strict=True))) if k in ("bigint", "double") and not n.endswith("id")), None)
    best = None
    for i, (n, k) in enumerate(zip(names, kinds, strict=True)):
        different = len({r[i] for r in rows})
        if k == "varchar" and 2 <= different <= max(3, len(rows) // 3) and (best is None or different > best[0]) and different <= 60:
            best = (different, n)
    return figure, best[1] if best else None


def review(text: str, tests_text: str, figure: str | None, group: str | None, tolerance: float) -> dict:
    if not 0 <= tolerance <= 100:
        raise Wrong("The tolerance must be from 0 to 100 percent.")
    names, kinds, rows = read_csv(text)
    auto_figure, auto_group = guess(names, kinds, rows)
    figure, group = figure or auto_figure, group or auto_group
    if group is None:
        raise Wrong("No text column splits the rows into groups, such as a county or an office. Add one.")
    if group not in names or (figure and figure not in names):
        raise Wrong("Choose columns that are in the table.")
    if group == figure:
        raise Wrong("The figure and the group must be different columns.")
    if figure and kinds[names.index(figure)] not in ("bigint", "double"):
        raise Wrong(f"{figure} is not a column of numbers.")
    con = connect("60MB")
    try:
        con.execute("create schema good")
        fill(con, "good", TABLE, ", ".join(f"{q(n)} {k}" for n, k in zip(names, kinds, strict=True)), rows)
        columns = {TABLE: columns_of(con, "good")[TABLE]}
        newest = [max(r[i] for r in rows if r[i]) for i, k in enumerate(kinds) if k == "date"]
        now = State("good", None, max(newest) if newest else date.today())
        tests, skipped = testfile.read(tests_text)
        for t in tests:
            check_names(t, columns)
        return _judge(con, columns, now, tests, skipped, figure, group, tolerance)
    finally:
        con.close()


def _judge(con, columns, now: State, tests: list[Test], skipped: list[str], figure: str | None, group: str, tolerance: float) -> dict:
    from .checks import failures

    g, f = q(group), q(figure) if figure else None
    value = f"sum({f})" if f else "count(*)"
    biggest = [r[0] for r in con.execute(f"select {g} from good.{TABLE} where {g} is not null group by {g} order by abs({value}) desc nulls last, {g} limit 2").fetchall()]
    one, two = biggest[0], biggest[-1]
    is_text = [c for c, k in columns[TABLE].items() if k == "VARCHAR"]
    label = f"sum of {figure}" if figure else "number of rows"
    plans: list[tuple[str, str, str, list]] = [
        ("twice", f"{one} is loaded twice", "insert into {t} select * from {t} where " + f"{g} = ?", [one]),
        ("absent", f"{two} does not arrive", "delete from {t} where " + f"{g} = ?", [two]),
        ("cut", "The file is cut off", "delete from {t} where rowid >= (select floor(count(*) * 0.9) from {t})", []),
        ("spelling", f"{one} is spelled in a new way", "update {t} set " + f"{g} = {g} || ' (new)' where {g} = ?", [one]),
        ("lost", f"{group} is empty in some rows", "update {t} set " + f"{g} = null where {g} = ? and rowid % 2 = 0", [one]),
    ]
    if f:
        plans.append(("cents", f"{two} reports {figure} in hundredths", "update {t} set " + f"{f} = {f} * 100 where {g} = ?", [two]))
        plans.append(("empty", f"{figure} is empty for {one}", "update {t} set " + f"{f} = null where {g} = ?", [one]))
        plans.append(("sign", f"{one} sends {figure} with a minus", "update {t} set " + f"{f} = -abs({f}) where {g} = ?", [one]))
    zero = next((c for c in is_text if con.execute(f"select count(*) from good.{TABLE} where {q(c)} similar to '0[0-9]+'").fetchone()[0]), None)
    if zero:
        plans.append(("zeros", f"{zero} loses its leading zeros", "update {t} set " + f"{q(zero)} = ltrim({q(zero)}, '0') where {q(zero)} similar to '0[0-9]+'", []))

    def report(schema: str) -> dict[str, float]:
        return {str(k): float(v or 0) for k, v in con.execute(f"select coalesce({g}, '(empty)'), {value} from {schema}.{TABLE} group by 1").fetchall()}

    red = [t for t in tests if failures(con, t, now)]
    able = [t for t in tests if t not in red]
    pool = [t for t in draw(con, columns, [now], (group,)) if not failures(con, t, now) and t.kind != "row_count_change"]
    right, faults, missed, masks = report("good"), [], 0, [0] * len(pool)
    for i, (key, title, sql, params) in enumerate(plans):
        con.execute(f"create schema {key}; create table {key}.{TABLE} as select * from good.{TABLE}")
        con.execute(sql.format(t=f"{key}.{TABLE}"), params)
        s = State(key, "good", now.today)
        after = report(key)
        rows = [{"group": n, "right": right.get(n, 0.0), "wrong": after.get(n, 0.0)} for n in sorted(right.keys() | after.keys()) if right.get(n, 0.0) != after.get(n, 0.0)]
        off = max((abs(r["wrong"] - r["right"]) * 100 / abs(r["right"]) if r["right"] else 100.0 for r in rows), default=0.0)
        hits = [t for t in able if failures(con, t, s)]
        stop = [t for t in hits if not t.warn]
        state = "caught" if stop else "harmless" if off <= tolerance else "warned" if hits else "missed"
        if state in ("warned", "missed"):
            missed |= 1 << i
        for j, t in enumerate(pool):
            if failures(con, t, s):
                masks[j] |= 1 << i
        faults.append({"id": key, "title": title, "state": state, "by": [t.label for t in stop or hits], "off": round(off, 1), "rows": rows[:4],
                       "right": round(sum(right.values()), 2), "wrong": round(sum(after.values()), 2)})
        con.execute(f"drop table {key}.{TABLE}")
    distinct: dict[int, Test] = {}
    for m, t in sorted(((m & missed, t) for m, t in zip(masks, pool, strict=True) if m & missed and t not in tests), key=lambda x: cost_order(x[1])):
        distinct.setdefault(m, t)
    chosen = list(distinct.values())
    offer = spend([offers(list(distinct), [t.minutes for t in chosen], missed)], [[1] * len(plans)], 40 * 60)[0]
    new = [chosen[i] for i in offer.tests]
    for i, x in enumerate(faults):
        x["silent"] = x["state"] in ("missed", "warned") and not offer.mask >> i & 1
    return {"figure": figure, "group": group, "label": label, "numbers": [c for c, k in columns[TABLE].items() if is_number(k)], "texts": is_text,
            "tests": len(tests), "red": [t.label for t in red], "skipped": skipped, "faults": faults, "reach": missed.bit_count(),
            "add": [{"label": t.label, "minutes": t.minutes} for t in new], "yaml": testfile.add(testfile_or_empty(tests), new) if new else ""}


def testfile_or_empty(tests: list[Test]) -> str:
    return testfile.add("models: []", tests) if tests else "models: []"
