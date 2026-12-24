"""Reads a pasted score table. Every refusal names the line and what to change."""
import csv
import io

from .rules import Row

COLUMNS = ["session", "week", "customer", "person", "work", "skill", "v3", "v4", "human", "transcript_kept"]
MAX_ROWS, MAX_CELLS, MAX_CUSTOMERS = 6000, 30, 50


class BadTable(ValueError):
    pass


def _score(text: str, name: str, at: int) -> float | None:
    text = text.strip()
    if not text:
        return None
    try:
        value = float(text)
    except ValueError:
        value = -1
    if not 0 <= value <= 100:
        raise BadTable(f"Line {at}: {name} is “{text[:20]}”. Use a number from 0 to 100, or leave it empty.")
    return value


def parse(text: str) -> list[Row]:
    reader = csv.reader(io.StringIO(text.strip().lstrip("\ufeff")))
    try:
        head = [h.strip().lower() for h in next(reader, [])]
        missing = [c for c in COLUMNS if c not in head]
        if missing:
            raise BadTable(f"The first line must name the columns. Missing: {', '.join(missing)}.")
        at = {c: head.index(c) for c in COLUMNS}
        rows, seen = [], {}
        for cells in reader:
            n = reader.line_num
            if not any(c.strip() for c in cells):
                continue
            if len(cells) < len(head):
                raise BadTable(f"Line {n}: {len(cells)} values, but the first line names {len(head)} columns.")
            if len(rows) == MAX_ROWS:
                raise BadTable(f"More than {MAX_ROWS} scores. Paste fewer weeks or fewer skills.")
            got = {c: cells[i].strip() for c, i in at.items()}
            for c in ("session", "customer", "person", "work", "skill"):
                if not got[c] or len(got[c]) > 60 or "|" in got[c]:
                    raise BadTable(f"Line {n}: {c} is empty, longer than 60 characters, or contains “|”.")
            if not (got["week"].isascii() and got["week"].isdigit() and 0 < int(got["week"][:9]) < 10000):
                raise BadTable(f"Line {n}: week is “{got['week'][:20]}”. Use a whole number such as 13.")
            kept = {"yes": True, "no": False}.get(got["transcript_kept"].lower())
            if kept is None:
                raise BadTable(f"Line {n}: transcript_kept must be yes or no.")
            key = (got["session"], got["work"], got["skill"])
            if key in seen:
                raise BadTable(f"Line {n}: session {key[0]} has {key[2]} already on line {seen[key]}.")
            seen[key] = n
            rows.append(Row(got["session"], int(got["week"]), got["customer"], got["person"], got["work"], got["skill"],
                            _score(got["v3"], "v3", n), _score(got["v4"], "v4", n), _score(got["human"], "human", n), kept))
    except csv.Error as error:
        raise BadTable(f"Line {reader.line_num}: this is not a CSV table ({error}).") from error
    if not rows:
        raise BadTable("There are no scores below the first line.")
    if len({(r.work, r.skill) for r in rows}) > MAX_CELLS:
        raise BadTable(f"More than {MAX_CELLS} pairs of work and skill. Paste fewer.")
    if len({r.customer for r in rows}) > MAX_CUSTOMERS:
        raise BadTable(f"More than {MAX_CUSTOMERS} customers. Paste fewer.")
    return rows


def dump(rows: list[Row]) -> str:
    out = io.StringIO()
    write = csv.writer(out, lineterminator="\n")
    write.writerow(COLUMNS)
    show = lambda v: "" if v is None else f"{v:g}"
    for r in rows:
        write.writerow([r.session, r.week, r.customer, r.person, r.work, r.skill, show(r.v3), show(r.v4),
                        show(r.human), "yes" if r.kept else "no"])
    return out.getvalue()


def first_week_of_v4_alone(rows: list[Row]) -> int:
    old = [r.week for r in rows if r.v3 is not None]
    later = sorted({r.week for r in rows if r.v4 is not None and r.week > max(old, default=0)})
    if not old or not later:
        raise BadTable("There is no week that only v4 has scored, so there is nothing to release yet.")
    return later[0]
