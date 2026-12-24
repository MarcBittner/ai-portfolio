"""One visitor's Monday: the sample or a pasted table, plus the reads and settings the browser sends along."""
import csv
import io
import math

from pydantic import Field

from . import rules, sample
from .rules import MAX_CASES, Case, Settings, Strict, TaskRule

VERDICTS = ("ok", "minor", "critical")
COLUMNS = ["task", "group", "case", "live_judge", "new_judge", "live_nurse", "new_nurse",
           "live_seconds", "new_seconds", "live_cost", "new_cost"]
TEXTS = ["source", "live_output", "new_output"]
MAX_GROUPS = 30


class State(Strict):
    csv: str | None = Field(None, max_length=2_000_000)
    settings: Settings | None = None
    reads: dict[str, int] = Field({}, max_length=MAX_GROUPS)
    marks: dict[str, dict[str, tuple[str, str]]] = Field({}, max_length=MAX_GROUPS)


class BadTable(ValueError):
    pass


def parse(text: str) -> dict[str, list[Case]]:
    reader = csv.DictReader(io.StringIO(text.strip().lstrip("\ufeff")))
    try:
        rows = list(reader)
    except csv.Error as e:
        raise BadTable("This cannot be read as a table. One field is very long or broken: is a quotation mark missing?") from e
    header = [h.strip().lower() for h in reader.fieldnames or [] if h]
    missing = [c for c in COLUMNS if c not in header]
    if missing:
        raise BadTable(f"The first line must name the columns. Missing: {', '.join(missing)}")
    if not rows:
        raise BadTable("There is a header but no case below it")
    if len(rows) > MAX_CASES:
        raise BadTable(f"{len(rows):,} cases. The most this page takes is {MAX_CASES:,}")
    cells: dict[str, list[Case]] = {}
    seen, faults = set(), []
    for line, raw in enumerate(rows, 2):
        row = {k.strip().lower(): v.strip() for k, v in raw.items() if k and isinstance(v, str)}
        try:
            case = _row(row)
            key = (row["task"], row["group"], case.id)
            if key in seen:
                raise BadTable(f"case {case.id[:40]} is in this group twice")
            seen.add(key)
            cells.setdefault(f"{row['task']}|{row['group']}", []).append(case)
        except BadTable as e:
            faults.append(f"Row {line}: {e}")
    if faults:
        more = f" And {len(faults) - 5} more." if len(faults) > 5 else ""
        raise BadTable(". ".join(faults[:5]) + "." + more)
    if len(cells) > MAX_GROUPS:
        raise BadTable(f"{len(cells)} patient groups. The most this page takes is {MAX_GROUPS}")
    return cells


def _row(row: dict[str, str]) -> Case:
    for c in ("task", "group", "case"):
        if not row.get(c):
            raise BadTable(f"{c} is empty")
        if len(row[c]) > 80:
            raise BadTable(f"{c} is longer than 80 characters")
    if "|" in row["task"]:
        raise BadTable("task must not contain the character |")
    v = {c: row.get(c, "").lower() for c in COLUMNS[3:7]}
    for c in COLUMNS[3:5]:
        if v[c] not in VERDICTS:
            raise BadTable(f'{c} is "{v[c][:20]}", expected ok, minor or critical')
    for c in COLUMNS[5:7]:
        if v[c] and v[c] not in VERDICTS:
            raise BadTable(f'{c} is "{v[c][:20]}", expected ok, minor, critical or empty')
    if bool(v["live_nurse"]) != bool(v["new_nurse"]):
        raise BadTable("a nurse reads both outputs or neither, but only one verdict is filled in")
    numbers = []
    for c in COLUMNS[7:]:
        try:
            x = float(row.get(c, ""))
        except ValueError:
            x = math.nan
        if not 0 <= x <= 1e6:
            raise BadTable(f'{c} is "{row.get(c, "")[:20]}", expected a number from 0 to 1,000,000')
        numbers.append(x)
    return Case(row["case"], v["live_judge"], v["new_judge"], v["live_nurse"] or None, v["new_nurse"] or None, *numbers,
                *(row.get(t, "")[:2000] for t in TEXTS))


def template() -> str:
    """A small table in the right shape, cut from the sample."""
    out = io.StringIO()
    w = csv.writer(out, lineterminator="\n")
    w.writerow(COLUMNS + TEXTS)
    for key, cases in list(sample.load()[0].items())[2:4]:
        for c in cases[:130]:
            task, group = key.split("|")
            w.writerow([task, group, c.id, c.live_judge, c.new_judge, c.live_nurse or "", c.new_nurse or "", c.live_seconds,
                        c.new_seconds, c.live_cost, c.new_cost, c.source, c.live_output, c.new_output])
    return out.getvalue()


def reading_order(cases: list[Case]) -> list[Case]:
    unread = [c for c in cases if not c.read]
    return [c for c in unread if c.flagged] + [c for c in unread if not c.flagged]


def _apply(state: State, cells: dict[str, list[Case]], sealed: dict) -> dict[str, list[Case]]:
    out = {}
    for key, cases in cells.items():
        k = max(0, state.reads.get(key, 0)) if sealed else 0
        marks = state.marks.get(key, {})
        # a case marked by hand is already read, so the week's reads go to the others
        due = {c.id for c in [c for c in reading_order(cases) if c.id not in marks][:k]}
        done = []
        for c in cases:
            verdicts = marks.get(c.id) or (sealed[c.id] if c.id in due else None)
            if verdicts:
                if any(v not in VERDICTS for v in verdicts):
                    raise BadTable("A nurse verdict is ok, minor or critical")
                c = c._replace(live_nurse=verdicts[0], new_nurse=verdicts[1])
            done.append(c)
        out[key] = done
    return out


def resolve(state: State) -> tuple[dict[str, list[Case]], Settings]:
    own = state.csv is not None
    cells, sealed = (parse(state.csv), {}) if own else sample.load()
    cells = _apply(state, cells, sealed)
    s = (state.settings or Settings()).model_copy(deep=True)
    tasks = {key.split("|", 1)[0] for key in cells}
    s.tasks = {t: s.tasks.get(t) or (sample.TASKS[t]["rule"] if t in sample.TASKS else TaskRule()) for t in sorted(tasks)}
    known = {} if own else sample.volumes()
    s.volumes = {key: min(10**8, max(0, s.volumes.get(key, known.get(key, 10_000)))) for key in cells}
    return cells, s


def build(state: State) -> dict:
    cells, s = resolve(state)
    assessed = [rules.assess(key, cases, s) for key, cases in cells.items()]
    p = rules.plan(assessed, s)
    for pick in p["picks"]:
        pick["cases"] = [c.id for c in reading_order(cells[pick["id"]])[:pick["reads"]]]
    names = {t: {k: sample.TASKS[t][k] for k in ("live", "new", "critical")} if t in sample.TASKS else
             {"live": "Live model", "new": "New model", "critical": "your nurses marked the output critical"} for t in s.tasks}
    return {"own": state.csv is not None, "groups": assessed, "plan": p, "summary": rules.summary(assessed),
            "settings": s.model_dump(), "tasks": names}


def look(state: State, key: str) -> dict:
    """The cases behind one group: every critical error a nurse confirmed, and the next ones to read."""
    cells, _ = resolve(state)
    if key not in cells:
        raise KeyError(key)

    def show(c: Case) -> dict:
        return {k: getattr(c, k) for k in ("id", "source", "live_output", "new_output", "live_judge", "new_judge",
                                           "live_nurse", "new_nurse")}

    cases, marks = cells[key], state.marks.get(key, {})
    found = [show(c) for c in cases if "critical" in (c.live_nurse, c.new_nurse)]
    found.sort(key=lambda c: c["new_nurse"] != "critical")
    return {"errors": found, "next": [show(c) for c in reading_order(cases)[:3]],
            "marked": [show(c) for c in cases if c.id in marks]}
