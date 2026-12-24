"""Reads one source file with one resolved configuration. Every integration runs through this code."""

import csv
import io
from dataclasses import dataclass, field
from datetime import date

from .config import FIELDS, date_pattern


@dataclass(frozen=True)
class File:
    name: str
    day: str
    text: str


@dataclass(frozen=True)
class Row:
    plan: str
    tier: str
    effective_date: str
    end_date: str | None
    premium: int


@dataclass
class Problem:
    kind: str
    field: str | None
    message: str
    line: int | None = None
    raw: str | None = None
    count: int = 1


@dataclass
class Result:
    status: str  # ok, failed (cannot be read) or held (readable, stopped by a safety check)
    rows: dict[str, Row] = field(default_factory=dict)
    problem: Problem | None = None


class Bad(Exception):
    def __init__(self, kind, fieldname, message):
        super().__init__(message)
        self.kind, self.field = kind, fieldname


def read_date(raw: str, formats: str | list[str], fieldname: str) -> str:
    for fmt in [formats] if isinstance(formats, str) else formats:
        m = date_pattern(fmt).fullmatch(raw)
        if m:
            try:
                return date(int(m["y"]), int(m["m"]), int(m["d"])).isoformat()
            except ValueError:
                continue
    shown = formats if isinstance(formats, str) else " or ".join(formats)
    raise Bad("bad_date", fieldname, f'{fieldname} "{raw[:40]}" is not a date in {shown}')


def read_premium(raw: str) -> int:
    whole, dot, cents = raw.partition(".")
    if not (whole.isascii() and whole.isdigit() and len(whole) <= 7) or (dot and not (len(cents) == 2 and cents.isascii() and cents.isdigit())):
        raise Bad("bad_amount", "premium", f'premium "{raw[:40]}" is not an amount such as 128.40')
    return int(whole) * 100 + int(cents or 0)


def split(cfg: dict, text: str) -> tuple[list[str], list[tuple[int, list[str]]], int | None]:
    """Header, numbered records and the count the trailer promises."""
    lines = [(i, s) for i, s in enumerate(text.splitlines(), 1) if s.strip()]
    promised = None
    if lines and lines[-1][1].startswith("TRL"):
        digits = lines.pop()[1][3:].strip(" ,|;\t")
        promised = int(digits) if digits.isascii() and digits.isdigit() and len(digits) < 10 else -1
    if cfg["format"] == "fixed":
        spans = [cfg["positions"].get(f) for f in FIELDS]
        return list(FIELDS), [(i, [s[a[0] : a[1]].strip() if a else "" for a in spans]) for i, s in lines], promised
    records = [(i, [c.strip() for c in next(csv.reader(io.StringIO(s), delimiter=cfg["delimiter"]))]) for i, s in lines]
    return (records[0][1] if records else []), records[1:], promised


def columns(cfg: dict, header: list[str]) -> dict[str, int]:
    if cfg["format"] == "fixed":
        return {f: i for i, f in enumerate(FIELDS)}
    out = {}
    for name in FIELDS:
        accepted = cfg["columns"].get(name, [])
        accepted = [accepted] if isinstance(accepted, str) else accepted
        found = [h for h in accepted if h in header]
        if len(found) > 1 or (found and header.count(found[0]) > 1):
            raise Bad("two_columns", name, f"Two columns could be {name}: {', '.join(found)}")
        if not found:
            raise Bad("missing_column", name, f'No column "{" or ".join(accepted)}" for {name}')
        out[name] = header.index(found[0])
    return out


def read(cfg: dict, file: File) -> Result:
    if not file.text.strip():
        return Result("failed", problem=Problem("empty", None, "The file is empty"))
    header, records, promised = split(cfg, file.text)
    try:
        at = columns(cfg, header)
    except Bad as e:
        return Result("failed", problem=Problem(e.kind, e.field, str(e), 1, file.text.split("\n")[0][:200]))
    rows: dict[str, Row] = {}
    problem = None
    for line, cells in records:
        try:
            member, row = read_row(cfg, at, cells)
            if member in rows:
                raise Bad("repeated_member", "member_id", f"Member {member} is in the file twice")
            rows[member] = row
        except Bad as e:
            if problem:
                problem.count += 1
            else:
                problem = Problem(e.kind, e.field, str(e), line, cfg.get("delimiter", " ").join(cells)[:200])
    if problem:
        return Result("failed", rows, problem)
    if not rows:
        return Result("failed", problem=Problem("empty", None, "The file has no member rows"))
    if cfg["checks"]["trailer_count"] and promised != len(rows):
        said = "has no trailer line" if promised is None else f"says {promised if promised >= 0 else 'something unreadable'}"
        return Result("failed", rows, Problem("trailer", None, f"The trailer {said}, the file holds {len(rows)} members"
                      if promised is not None else f"The file {said}, so its {len(rows)} members cannot be confirmed"))
    return Result("ok", rows)


def read_row(cfg: dict, at: dict[str, int], cells: list[str]) -> tuple[str, Row]:
    try:
        v = {name: cells[i] for name, i in at.items()}
    except IndexError:
        raise Bad("short_row", None, "The row has fewer columns than the header") from None
    if not v["member_id"] or not v["plan"]:
        raise Bad("blank", "member_id" if not v["member_id"] else "plan", "member_id and plan must not be blank")
    if v["tier"] not in cfg["tiers"]:
        raise Bad("unknown_code", "tier", f'Coverage tier code "{v["tier"][:40]}" has no meaning in the configuration')
    return v["member_id"], Row(
        v["plan"],
        cfg["tiers"][v["tier"]],
        read_date(v["effective_date"], cfg["date_format"], "effective_date"),
        read_date(v["end_date"], cfg["date_format"], "end_date") if v["end_date"] else None,
        read_premium(v["premium"]),
    )


def compare(cfg: dict, rows: dict[str, Row], known: dict[str, Row]) -> Problem | None:
    """Checks against what was last accepted: a readable file can still be wrong."""
    if not known:
        return None
    both = [m for m in rows if m in known]
    missing = len(known) - len(both)
    if cfg["mode"] == "full" and missing / len(known) > cfg["checks"]["max_missing_share"]:
        return Problem("missing_members", None,
                       f"{missing} of {len(known)} covered members are absent. A full file ends their coverage")
    moved = [m for m in both if rows[m].effective_date != known[m].effective_date]
    if both and len(moved) / len(both) > cfg["checks"]["max_moved_share"]:
        m = moved[0]
        return Problem("moved_dates", "effective_date",
                       f"Start dates moved for {len(moved)} of {len(both)} known members, "
                       f"such as {m}: {known[m].effective_date} became {rows[m].effective_date}")
    return None


def run(cfg: dict, files: list[File], known: dict[str, Row]) -> list[Result]:
    """Runs waiting files oldest first and stops at the first that may not load: later ones build on it."""
    out = []
    for f in files:
        r = read(cfg, f)
        if r.status == "ok" and (p := compare(cfg, r.rows, known)):
            r = Result("held", r.rows, p)
        out.append(r)
        if r.status != "ok":
            break
        known = {**known, **r.rows} if cfg["mode"] == "changes" else r.rows
    return out


def distance(rows: dict[str, Row], known: dict[str, Row]) -> int:
    """How many values differ from the last accepted ones, over members in both."""
    return sum(getattr(rows[m], f) != getattr(known[m], f) for m in rows if m in known for f in FIELDS[1:])
