"""Reads the three exports. A row that cannot be trusted is refused with its line, never guessed."""

import csv
import io
from dataclasses import dataclass, field
from datetime import date

COLUMNS = {
    "releases": ["release", "team", "date", "flows", "state"],
    "results": ["release", "test", "flow", "layer", "result"],
    "escapes": ["escape", "release", "flow", "severity", "hours", "found", "what"],
}
MAX_ROWS = {"releases": 400, "results": 8000, "escapes": 200}
MAX_NAME = 200
RESULTS = {
    "passed": "passed", "pass": "passed",
    "failed": "failed", "fail": "failed",
    "passed on rerun": "rerun", "rerun": "rerun", "flaky": "rerun",
    "blocked": "blocked",
    "not run": "not_run", "skipped": "not_run",
}


class BadRows(Exception):
    def __init__(self, errors: list[str]):
        super().__init__("; ".join(errors[:3]))
        self.errors = errors[:12] + ([f"and {len(errors) - 12} more"] if len(errors) > 12 else [])


@dataclass(frozen=True)
class Row:
    test: str
    flow: str
    layer: str
    result: str
    earlier_runs: int = 0
    earlier_reruns: int = 0


@dataclass(frozen=True)
class Escape:
    id: str
    release: str
    flow: str
    severity: int
    hours: float
    found: date
    what: str


@dataclass
class Release:
    id: str
    team: str
    day: date
    flows: list[str]
    waiting: bool
    rows: dict[str, list[Row]] = field(default_factory=dict)
    escapes: dict[str, list[Escape]] = field(default_factory=dict)


@dataclass
class Data:
    releases: list[Release]
    tested_flows: set[str]


def _rows(table: str, text: str, errors: list[str]) -> list[tuple[int, dict[str, str]]]:
    text = text.lstrip("\ufeff").strip("\r\n")
    head = text.split("\n", 1)[0]
    delimiter = max(",;\t", key=head.count)
    reader = csv.reader(io.StringIO(text), delimiter=delimiter)
    out: list[tuple[int, dict[str, str]]] = []
    try:
        names = [h.strip().lower() for h in next(reader, [])]
        missing = [c for c in COLUMNS[table] if c not in names]
        if missing:
            errors.append(f"{table}: the first line must name the columns; missing: {', '.join(missing)}")
            return []
        for cells in reader:
            if not any(c.strip() for c in cells):
                continue
            if len(cells) != len(names):
                errors.append(f"{table} line {reader.line_num}: {len(cells)} values for {len(names)} columns")
                continue
            row = {n: c.strip() for n, c in zip(names, cells, strict=True)}
            long = [c for c in COLUMNS[table] if c not in ("flows", "what") and len(row[c]) > MAX_NAME]
            if long:
                errors.append(f"{table} line {reader.line_num}: {long[0]} is longer than {MAX_NAME} characters")
                continue
            out.append((reader.line_num, {c: row[c] for c in COLUMNS[table]}))
            if len(out) > MAX_ROWS[table]:
                errors.append(f"{table}: more than {MAX_ROWS[table]} rows")
                return []
    except csv.Error as e:
        errors.append(f"{table} line {reader.line_num}: {e}")
    return out


def _day(text: str) -> date | None:
    try:
        return date.fromisoformat(text)
    except ValueError:
        return None


def _releases(text: str, errors: list[str]) -> dict[str, Release]:
    out: dict[str, Release] = {}
    for line, r in _rows("releases", text, errors):
        at = f"releases line {line}"
        day = _day(r["date"])
        flows = list(dict.fromkeys(f.strip() for f in r["flows"].split("|") if f.strip()))
        if not r["release"] or not r["team"]:
            errors.append(f"{at}: release and team must be filled in")
        elif r["release"] in out:
            errors.append(f"{at}: release {r['release']} is listed twice")
        elif not day:
            errors.append(f"{at}: date '{r['date']}' is not a day like 2026-10-05")
        elif not flows:
            errors.append(f"{at}: name at least one changed flow, several with | between them")
        elif r["state"].lower() not in ("shipped", "waiting"):
            errors.append(f"{at}: state '{r['state']}' must be shipped or waiting")
        else:
            out[r["release"]] = Release(r["release"], r["team"], day, flows, r["state"].lower() == "waiting")
    return out


def _results(text: str, releases: dict[str, Release], errors: list[str]) -> dict[str, str]:
    flow_of: dict[str, str] = {}
    seen: set[tuple[str, str]] = set()
    for line, r in _rows("results", text, errors):
        at, result = f"results line {line}", RESULTS.get(r["result"].lower())
        if r["release"] not in releases:
            errors.append(f"{at}: release '{r['release']}' is not in the releases table")
        elif not r["test"] or not r["flow"]:
            errors.append(f"{at}: test and flow must be filled in")
        elif not result:
            errors.append(f"{at}: result '{r['result']}' must be passed, failed, passed on rerun, blocked or not run")
        elif (r["release"], r["test"]) in seen:
            errors.append(f"{at}: {r['test']} has two results for {r['release']}; give the last result, once")
        elif flow_of.setdefault(r["test"], r["flow"]) != r["flow"]:
            errors.append(f"{at}: {r['test']} is on flow '{r['flow']}' here and on '{flow_of[r['test']]}' before")
        else:
            seen.add((r["release"], r["test"]))
            releases[r["release"]].rows.setdefault(r["flow"], []).append(Row(r["test"], r["flow"], r["layer"], result))
    return flow_of


def _escapes(text: str, releases: dict[str, Release], errors: list[str]) -> None:
    seen: set[str] = set()
    for line, r in _rows("escapes", text, errors):
        at, found = f"escapes line {line}", _day(r["found"])
        rel = releases.get(r["release"])
        try:
            hours = float(r["hours"])
        except ValueError:
            hours = -1
        if not r["escape"] or r["escape"] in seen:
            errors.append(f"{at}: every escaped defect needs its own number")
        elif not rel:
            errors.append(f"{at}: release '{r['release']}' is not in the releases table")
        elif rel.waiting:
            errors.append(f"{at}: {r['release']} is still waiting, so nothing can have escaped from it")
        elif not r["flow"]:
            errors.append(f"{at}: flow must be filled in")
        elif r["severity"] not in ("1", "2", "3", "4"):
            errors.append(f"{at}: severity must be 1, 2, 3 or 4")
        elif not 0 <= hours <= 10_000:
            errors.append(f"{at}: hours '{r['hours']}' must be a number from 0 to 10000")
        elif not found or found < rel.day:
            errors.append(f"{at}: found '{r['found']}' must be a day on or after the release, {rel.day}")
        else:
            seen.add(r["escape"])
            e = Escape(r["escape"], rel.id, r["flow"], int(r["severity"]), hours, found, r["what"])
            rel.escapes.setdefault(e.flow, []).append(e)


def _add_history(releases: list[Release]) -> None:
    """Counts, for each result, what was known about the test on the day of that release."""
    runs: dict[str, list[tuple[date, bool, date | None]]] = {}
    for rel in releases:
        for flow, rows in rel.rows.items():
            proven = min((e.found for e in rel.escapes.get(flow, [])), default=None)
            for row in rows:
                if row.result in ("passed", "failed", "rerun"):
                    runs.setdefault(row.test, []).append((rel.day, row.result == "rerun", proven))
    for rel in releases:
        for rows in rel.rows.values():
            for i, row in enumerate(rows):
                before = [r for r in runs.get(row.test, []) if r[0] < rel.day]
                noise = [r for r in before if r[1] and not (r[2] and r[2] <= rel.day)]
                rows[i] = Row(row.test, row.flow, row.layer, row.result, len(before), len(noise))


def _add_missing(releases: list[Release], flow_of: dict[str, str]) -> None:
    """A flow in play without any result is given 'not run' for the tests that already existed."""
    first: dict[str, date] = {}
    layer: dict[str, str] = {}
    for rel in releases:
        for rows in rel.rows.values():
            for row in rows:
                first[row.test] = min(rel.day, first.get(row.test, rel.day))
                layer[row.test] = row.layer
    tests: dict[str, list[str]] = {}
    for test, flow in flow_of.items():
        if test in first:
            tests.setdefault(flow, []).append(test)
    for rel in releases:
        for flow in {*rel.flows, *rel.escapes} - {*rel.rows}:
            known = [Row(t, flow, layer[t], "not_run") for t in tests.get(flow, []) if first[t] <= rel.day]
            if known:
                rel.rows[flow] = known


def read_tables(tables: dict[str, str]) -> Data:
    errors: list[str] = []
    releases = _releases(tables.get("releases", ""), errors)
    if errors:
        raise BadRows(errors)
    flow_of = _results(tables.get("results", ""), releases, errors)
    _escapes(tables.get("escapes", ""), releases, errors)
    if not errors and not any(not r.waiting for r in releases.values()):
        errors.append("releases: there is no shipped release to replay")
    if errors:
        raise BadRows(errors)
    ordered = sorted(releases.values(), key=lambda r: r.day)
    _add_missing(ordered, flow_of)
    _add_history(ordered)
    return Data(ordered, set(flow_of.values()))
