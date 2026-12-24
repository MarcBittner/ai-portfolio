"""Decides what to rebuild after a bad load, for which days, when, and who hears about it."""

import re
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta

from pydantic import BaseModel, Field, field_validator, model_validator

from backfill.project import IDENT, Model, Project, Source
from backfill.reading import Col, Reading, Rel, Unreadable, bucket_end, read_select
from backfill.schedule import SIZES, Job, credits, loaded_through, run_minutes, schedule

EVERY_ROW = "*"


class PlanError(ValueError):
    pass


class Inputs(BaseModel):
    source: str = Field(max_length=200)
    column: str = Field(max_length=200)
    date_column: str = Field(max_length=200)
    bad_from: date
    bad_to: date
    today: date
    start: datetime
    keep_days: int | None = Field(default=None, ge=1, le=3650)
    credit_cap: float = Field(default=60, ge=0, le=100_000)
    dollars_per_credit: float = Field(default=3, ge=0, le=1000)
    night_from: str = "01:00"
    night_to: str = "03:30"
    speedup: float = Field(default=1.7, ge=1, le=2)
    history_days: int = Field(default=138, ge=1, le=10_000)

    @field_validator("night_from", "night_to")
    @classmethod
    def _is_clock(cls, v: str) -> str:
        if not re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", v):
            raise ValueError("The nightly load times must look like 01:00.")
        return v

    @model_validator(mode="after")
    def _makes_sense(self):
        self.start = self.start.replace(tzinfo=None, second=0, microsecond=0)
        if self.bad_to < self.bad_from:
            raise ValueError("The last bad day is before the first one.")
        if self.start.date() < self.today:
            raise ValueError("The repair cannot start in the past.")
        if self.bad_to >= self.today:
            raise ValueError("The last bad day must be before today: repair after the source is fixed.")
        if (self.bad_to - self.bad_from).days > 3650 or (self.start.date() - self.today).days > 366 or self.bad_from.year < 1990:
            raise ValueError("Those dates are too far apart.")
        if self.night_from == self.night_to:
            raise ValueError("The nightly load must start and end at different times.")
        return self


@dataclass
class Step:
    model: Model
    action: str
    span: tuple[date, date, str] | None
    days: int
    why: list[str]
    sql: list[str] = field(default_factory=list)
    lost: tuple[date, date, str] | None = None
    still_wrong: tuple[date, date] | str | None = None


@dataclass
class Assessment:
    steps: dict[str, Step]
    rels: dict[str, Rel]
    views: list[str]
    untouched: list[Model]
    oldest_kept: date | None
    last_day: date


def _d(day: date) -> str:
    return f"{day.day} {day:%b}"


def _when(t: datetime) -> str:
    return f"{t:%a} {t.day} {t:%b} {t:%H:%M}"


def _days(lo: date, hi: date) -> str:
    return _d(lo) if lo == hi else f"{_d(lo)} to {_d(hi)}"


def _plural(n: int, word: str) -> str:
    return f"{n} {word}" + ("" if n == 1 else "s")


def _sized(size: str) -> str:
    name = SIZES[size][0]
    return f"{'an' if name[0] == 'X' else 'a'} {name}"


def downstream(project: Project, uid: str) -> list[Model]:
    reached = {uid}
    out = []
    for m in project.models.values():
        if reached.intersection(m.inputs):
            reached.add(m.uid)
            out.append(m)
    return out


def _source(project: Project, inputs: Inputs) -> Source:
    source = project.source(inputs.source)
    if source is None:
        raise PlanError(f"The project has no source called {inputs.source}.")
    column = inputs.column.lower()
    if not column:
        raise PlanError("Choose the bad column first.")
    for name in (column, inputs.date_column):
        if name and name != EVERY_ROW and not IDENT.fullmatch(name):
            raise PlanError(f"{name!r} is not a plain column name.")
    if column != EVERY_ROW and source.columns and column not in source.columns:
        raise PlanError(f"{inputs.source} has no column {inputs.column}.")
    return source


def _bad_source(source: Source, inputs: Inputs) -> Rel:
    column, day = inputs.column.lower(), inputs.date_column.lower()
    every = column == EVERY_ROW
    cols = {c: Col(bad=every) for c in source.columns}
    if not every:
        cols[column] = Col(bad=True)
    if day and column != day:
        cols[day] = Col(bad=every, span=(inputs.bad_from, inputs.bad_to, "day"))
    return Rel(cols, row=every, open=not source.columns)


def select_rows(model: Model, where: str = "") -> str:
    one_per_key = ""
    if model.strategy == "merge" and model.keys:
        keys = ", ".join(model.keys)
        one_per_key = f"\nqualify row_number() over (partition by {keys} order by {keys}) = 1"
    return f"select * from (\n{model.sql}\n) as fresh{where}{one_per_key}"


def between(model: Model, lo: date, hi: date) -> str:
    return f"\nwhere {model.day} between date '{lo}' and date '{hi}'"


def _statements(step: Step, stamp: date, parts: list[tuple[date, date]]) -> list[str]:
    m = step.model
    if step.action == "rebuild":
        return [f"create or replace table {m.relation} as\n{m.sql}"]
    if step.action == "correct":
        where = between(m, step.span[0], step.span[1]) if step.span else ""
        return [f"create or replace table {correction_name(m, stamp)} as\n{select_rows(m, where)}"]
    out = []
    for where in [between(m, lo, hi) for lo, hi in parts] or [""]:
        out += ["begin", f"delete from {m.relation}{where}", f"insert into {m.relation}\n{select_rows(m, where)}", "commit"]
    return out


def correction_name(m: Model, stamp: date) -> str:
    tail, quote = f"__correction_{stamp:%Y%m%d}", m.relation[-1]
    return m.relation[:-1] + tail + quote if quote in '"`' else m.relation + tail


def assess(project: Project, inputs: Inputs, last_day: date, landing_day: date) -> Assessment:
    """last_day is the newest day in the tables, landing_day the day on which landing is last read."""
    source = _source(project, inputs)
    oldest = landing_day - timedelta(days=inputs.keep_days) if inputs.keep_days else None
    rels: dict[str, Rel] = {source.uid: _bad_source(source, inputs)}  # as it is before the repair
    stale: dict[str, Rel] = {}  # what stays wrong after it
    reach = {uid: landing_day - timedelta(days=keep) for uid, keep in _keeps(project, inputs).items()}
    reached = {m.uid for m in downstream(project, source.uid)}
    steps, views, untouched = {}, [], []
    for m in project.models.values():
        if m.kind in ("view", "table"):
            reach[m.uid] = max((reach.get(i, date.min) for i in m.inputs), default=date.min)
        if m.uid not in reached:
            continue
        reading, problem = _read(project, m, rels, last_day)
        rel = rels[m.uid] = _through_key(m, reading)
        if m.kind == "view":
            views.append(m.name)
            if reach[m.uid] != date.min:
                reach[m.uid] += timedelta(days=min(reading.lookback, 4000))
        if not rel.tainted:
            if m.kind != "view":
                untouched.append(m)
            continue
        inherited = _read(project, m, stale, last_day)[0].rel if any(i in stale for i in m.inputs) else None
        inherited = inherited if inherited is not None and inherited.tainted else None
        if m.kind == "view":
            left = inherited
        else:
            step = _step(project, m, reading, problem, reach, last_day, inputs)
            feeds = [i for i in _roots(project, m.uid) if i in rels and rels[i].tainted]
            if step.action != "by_hand" and feeds and all(i in steps and steps[i].action == "by_hand" for i in feeds):
                names = ", ".join(project.models[i].name for i in feeds)
                step = Step(m, "by_hand", step.span, 0, [f"{names} cannot be rerun, so a rerun here would copy the same wrong rows", *step.why])
            steps[m.uid] = step
            own = _merge(inherited, _on_days(rel, m.day, step.lost)) if step.lost else inherited
            left = rel if step.action == "by_hand" else own
            step.still_wrong = _wrong_days(m, left, last_day)
            if step.action == "correct":
                left = rel  # models that read the sent table still read its first version
        if left is not None:
            stale[m.uid] = left
    return Assessment(steps, rels, views, untouched, oldest, last_day)


def _through_key(m: Model, reading: Reading) -> Rel:
    """A wrong key makes the load fold different rows into one, so rows go missing as well."""
    rel = reading.rel
    if m.kind == "incremental" and m.strategy != "append" and not rel.row and any(rel.cols.get(k, Col()).bad for k in m.keys):
        reading.notes.append("the bad column is part of its key, so rows were folded together. Check older rows with the same key")
        rel = reading.rel = Rel({n: Col(True, c.span) for n, c in rel.cols.items()}, True, rel.open)
    return rel


def _keeps(project: Project, inputs: Inputs) -> dict[str, int]:
    """Sources that delete old days, and after how many."""
    out = {s.uid: s.keep_days for s in project.sources.values() if s.keep_days}
    source = _source(project, inputs)
    if inputs.keep_days:
        return {**out, source.uid: inputs.keep_days}
    out.pop(source.uid, None)
    return out


def _read(project: Project, m: Model, rels: dict[str, Rel], last_day: date) -> tuple[Reading, str | None]:
    def lookup(path):
        found = rels.get(project.find(path) or "")
        return Rel(dict(found.cols), found.row, found.open) if found else None

    try:
        if not m.sql:
            raise Unreadable("the manifest holds no compiled SQL; run dbt compile first")
        return read_select(m.sql, lookup, last_day, project.trees), None
    except Unreadable as e:
        bad = any(i in rels and rels[i].tainted for i in m.inputs)
        return Reading(Rel(row=bad, open=True), 0, [], []), str(e)


def _on_days(rel: Rel, day: str | None, span) -> Rel:
    return Rel({n: Col(c.bad, span if n == day else None) for n, c in rel.cols.items()}, rel.row, rel.open)


def _merge(a: Rel | None, b: Rel) -> Rel:
    if a is None:
        return b
    cols = {}
    for n, c in b.cols.items():
        o = a.cols.get(n, Col())
        span = (min(o.span[0], c.span[0]), max(o.span[1], c.span[1]), c.span[2]) if o.span and c.span else None
        cols[n] = Col(o.bad or c.bad, span)
    return Rel(cols, a.row or b.row, a.open or b.open)


def _day_span(m: Model, rel: Rel, last_day: date):
    span = rel.cols[m.day].span if m.day and m.day in rel.cols else None
    return (span[0], min(span[1], last_day), span[2]) if span and span[0] != date.min else None


def _wrong_days(m: Model, rel: Rel | None, last_day: date):
    if rel is None:
        return None
    span = _day_span(m, rel, last_day)
    return (span[0], span[1]) if span else "all"


def _step(project: Project, m: Model, reading: Reading, problem: str | None, reach, last_day: date, inputs: Inputs) -> Step:
    rel, why = reading.rel, list(reading.notes)
    if problem:
        why.append(f"The SQL could not be read ({problem}), so every row counts as suspect")
    bad = [n for n, c in rel.cols.items() if c.bad]
    if bad and not rel.row:
        why.insert(0, f"carries the bad value in {', '.join(bad[:4])}")
    limit = max((reach.get(i, date.min) for i in m.inputs), default=date.min)
    span = _day_span(m, rel, last_day)

    def by_hand(reason: str) -> Step:
        return Step(m, "by_hand", span, 0, [reason, *why])

    if m.kind == "snapshot":
        return by_hand("a snapshot records what the table looked like each night, and a rerun cannot go back to those nights")
    if any(project.find(t) == m.uid for t in reading.tables):
        return by_hand("the SQL was compiled with its incremental filter, so a rerun would skip old days. Compile with --full-refresh")
    if m.kind == "table":
        return Step(m, "rebuild", None, 0, ["a plain table, built whole on every run", *why])
    if span is None:
        if limit != date.min:
            return by_hand(f"no date column ties its rows to the bad days, and landing only goes back to {_d(limit)}. "
                           "Rebuilding it whole would erase older history")
        why.insert(0, "no date column ties its rows to the bad days, so every day is replaced")
        return Step(m, "correct" if m.released else "replace_all", None, inputs.history_days, why)

    lo, hi, bucket = span
    first = lo
    while first <= hi and limit != date.min and first - timedelta(days=min(reading.lookback, 4000)) < limit:
        first = bucket_end(first, bucket) + timedelta(days=1)
    if first > hi:
        return by_hand(f"landing only goes back to {_d(limit)}, so none of {_days(lo, hi)} can be read again")
    step = Step(m, "correct" if m.released else "replace_days", (first, hi, bucket), 0, why)
    step.days = (min(bucket_end(hi, bucket), max(last_day, hi)) - first).days + 1
    if first > lo:
        step.lost = (lo, first - timedelta(days=1), bucket)
        why.insert(0, f"{_days(lo, first - timedelta(days=1))} left landing before the start")
    if m.released:
        why.insert(0, "already sent outside, so the sent rows stay and a correction goes next to them")
    elif m.strategy == "append":
        why.append("it appends, so a plain rerun would add every row a second time")
    elif rel.row:
        why.append("a merge would leave behind rows that should never have been there")
    return step


# --- cost, order and advice --------------------------------------------------------------


def _near_jobs(project: Project, uids: list[str], jobs: set[str]) -> list[str]:
    out: list[str] = []
    for uid in uids:
        if uid in jobs:
            out.append(uid)
        elif uid in project.models:
            out.extend(_near_jobs(project, project.models[uid].inputs, jobs))
    return list(dict.fromkeys(out))


def _due(product) -> datetime | None:
    if not product.due:
        return None
    try:
        return datetime.fromisoformat(str(product.due)).replace(tzinfo=None)
    except ValueError:
        raise PlanError(f"{product.label}: {str(product.due)[:40]!r} is not a date and time like 2026-11-17T07:00.") from None


def _jobs(project: Project, work: dict[str, tuple[int, bool]], inputs: Inputs, size: str) -> list[Job]:
    """work maps a model to the days it has to process and whether it can go day by day."""
    names = set(work)
    due: dict[str, datetime] = {}
    for p in project.products:
        when = _due(p)
        for uid in _near_jobs(project, p.inputs, names) if when else []:
            due[uid] = min(due.get(uid, when), when)
    return [
        Job(uid, run_minutes(m.fixed, m.per_day * days, size, inputs.speedup), _near_jobs(project, m.inputs, names), due.get(uid),
            fixed=m.fixed, units=days if by_day else 0)
        for uid, (days, by_day) in work.items() for m in [project.models[uid]]
    ]


def _run(project: Project, work, inputs: Inputs, start: datetime, size: str) -> dict:
    jobs = schedule(_jobs(project, work, inputs, size), start, (inputs.night_from, inputs.night_to))
    minutes = sum(j.minutes for j in jobs)
    return {"size": size, "jobs": jobs, "minutes": minutes, "credits": round(credits(minutes, size), 1),
            "end": max((j.end for j in jobs), default=start)}


def _products(project: Project, a: Assessment, run: dict) -> list[dict]:
    ends = {j.name: j.end for j in run["jobs"]}
    out = []
    for p in project.products:
        bad = [i for i in p.inputs if i in a.rels and a.rels[i].tainted]
        due = _due(p)
        item = {"name": p.name, "label": p.label, "owner": p.owner, "tier": p.tier, "due": due and due.isoformat(timespec="minutes"),
                "ready": None, "late": False, "stays_wrong": False}
        out.append(item)
        if not bad:
            item["status"] = "clean"
            item["message"] = f"{p.label} does not use the bad data. Nothing changes."
            continue
        ready = max((ends[j] for j in _near_jobs(project, bad, set(ends))), default=None)
        item["ready"] = ready and ready.isoformat(timespec="minutes")
        item["late"] = bool(due and ready and ready > due)
        steps = [a.steps[u] for u in _near_jobs(project, bad, set(a.steps))]
        wrong = [s for s in steps if s.still_wrong]
        first = min((i for i in (s.span for s in steps) if i), default=None)
        since = f" from {_d(first[0])}" if first else ""
        by = f"by {_when(ready)}" if ready else "later"
        if wrong or ready is None:
            item["stays_wrong"] = True
            which = " and ".join(dict.fromkeys(_unfixed(s) for s in wrong)) or "every day"
            rest = bool(ready and wrong) and all(s.span and s.still_wrong != "all" and s.still_wrong[1] < s.span[1] for s in wrong)
            if p.ai:
                item["status"] = "pause"
                item["message"] = (f"Please pause {p.label}. It answers from numbers that are wrong{since} and would state them without "
                                   f"a warning. The repair cannot fix {which}, so keep it off until we confirm a resend.")
                continue
            item["status"] = "incomplete"
            item["message"] = (f"{p.label}: numbers{since} are wrong. The repair cannot fix {which} without the original data. "
                               "Please mark that as not final until we confirm a resend.")
            if rest and any(s.action == "correct" for s in steps):
                item["message"] += f" What you sent stays on record. A correction for the other days will be ready {by}."
            elif rest:
                item["message"] += f" The other days are repaired {by}."
        elif any(s.action == "correct" for s in steps):
            item["status"] = "correct"
            item["message"] = (f"{p.label}: rows{since} were sent with a wrong value. What you sent stays on record. "
                               f"A dated correction will be ready {by} for you to send on.")
        elif p.ai:
            item["status"] = "pause"
            item["message"] = (f"Please pause {p.label}. It answers from numbers that are wrong{since} and would state them without "
                               f"a warning. It can be switched on again {by}, once the rebuilt numbers have been checked.")
        elif item["late"]:
            item["status"] = "late"
            item["message"] = (f"{p.label}: numbers{since} are wrong and the repair ends {by[3:]}, after your deadline of {_when(due)}. "
                               "Please hold it, or send the last correct version with a note.")
        else:
            item["status"] = "ship"
            item["message"] = f"{p.label}: numbers{since} were wrong. The repaired version is ready {by}. Please do not use it before then."
    return out


def _unfixed(s: Step) -> str:
    if s.still_wrong == "all" or not isinstance(s.still_wrong, tuple):
        return "every day that holds bad rows"
    lo, hi = s.still_wrong
    bucket = (s.span or s.lost or (None, None, "day"))[2]
    if bucket == "day":
        return _days(lo, hi)
    return f"the {bucket} from {_d(lo)}" if lo == hi else f"the {bucket}s from {_d(lo)} to {_d(hi)}"


def _late(products: list[dict]) -> list[dict]:
    return [p for p in products if p["late"]]


def _late_hours(option: dict) -> float:
    return sum((datetime.fromisoformat(p["ready"]) - datetime.fromisoformat(p["due"])).total_seconds() / 3600
               for p in _late(option["products"]) if p["ready"])


def _rank(option: dict):
    """Fewest lost days, then fewest broken promises, then the shortest delay, then the least money."""
    late = _late(option["products"])
    return option["lost_days"], sum(p["tier"] == 1 for p in late), len(late), round(_late_hours(option), 2), option["credits"]


def _settle(project: Project, inputs: Inputs, start: datetime, size: str, seen: dict) -> dict:
    """The end of the repair decides which nightly loads it meets, and those decide how much there is to repair."""
    night = (inputs.night_from, inputs.night_to)
    last_day, landing_day = loaded_through(start, night), start.date()
    landing = set(_keeps(project, inputs))
    while True:
        key = (last_day, landing_day)
        a = seen.get(key) or seen.setdefault(key, assess(project, inputs, *key))
        work = {uid: (s.days, s.action == "replace_days" and s.span[2] == "day") for uid, s in a.steps.items() if s.action != "by_hand"}
        run = _run(project, work, inputs, start, size)
        reads = [j.end.date() for j in run["jobs"] if landing & _roots(project, j.name)]
        then = (max(last_day, loaded_through(run["end"], night)), max([landing_day, *reads]))
        if then == key or (then[0] - start.date()).days > 60:
            break
        last_day, landing_day = then
    run["products"] = _products(project, a, run)
    run["over_cap"] = run["credits"] > inputs.credit_cap
    run["lost_days"] = _lost_days(a, inputs)
    run["assessment"] = a
    return run


def _roots(project: Project, uid: str) -> set[str]:
    """What a job reads directly, looking through views."""
    out = set()
    for i in project.models[uid].inputs:
        if i in project.models and project.models[i].kind == "view":
            out |= _roots(project, i)
        else:
            out.add(i)
    return out


def _choose(options: list[dict]) -> dict:
    allowed = [o for o in options if not o["over_cap"]]
    return min(allowed, key=_rank) if allowed else min(options, key=lambda o: o["credits"])


def _labels(products: list[dict]) -> str:
    names = [p["label"] for p in products]
    return " and ".join([", ".join(names[:-1]), names[-1]] if len(names) > 1 else names)


def _reasons(inputs: Inputs, a: Assessment, options: list[dict], best: dict) -> list[str]:
    out = []
    late = _late(best["products"])
    name = SIZES[best["size"]][0]
    if best["over_cap"]:
        out.append(f"Even the cheapest size needs {best['credits']:g} credits. Your cap is {inputs.credit_cap:g}.")
    cheaper = [o for o in options if o["credits"] < best["credits"]]
    if not best["jobs"]:
        pass
    elif cheaper:
        o = max(cheaper, key=lambda o: o["credits"])
        missed = [p for p in _late(o["products"]) if p["name"] not in {x["name"] for x in late}]
        cost = f"{SIZES[o['size']][0]} would cost {o['credits']:g} credits but"
        if o["lost_days"] > best["lost_days"]:
            out.append(f"{cost} read landing too late and lose {_plural(o['lost_days'] - best['lost_days'], 'more day')}.")
        elif missed:
            out.append(f"{cost} be late for {_labels(missed)}.")
        elif (longer := _late_hours(o) - _late_hours(best)) > 0:
            out.append(f"{cost} add {longer:.0f} more hours of delay, summed over the late products.")
    elif not late and not any(p["due"] for p in best["products"]):
        out.append(f"No product has a deadline, so the cheapest size will do: {name}.")
    elif not late:
        out.append(f"{name} is the cheapest size and it meets every deadline.")
    better = [o for o in options if o["over_cap"] and _rank(o)[:3] < _rank(best)[:3]]
    if late:
        out.append(f"{_labels(late)} will be late with a cap of {inputs.credit_cap:g} credits.")
        if not better and best["size"] != list(SIZES)[-1]:
            out.append("No larger size changes that.")
    if better:
        o = min(better, key=lambda o: (_rank(o)[:3], o["credits"]))
        still = {x["name"] for x in _late(o["products"])}
        saved = [p for p in late if p["name"] not in still]
        gain = [f"be in time for {_labels(saved)}"] if saved else []
        if o["lost_days"] < best["lost_days"]:
            gain.append(f"save {_plural(best['lost_days'] - o['lost_days'], 'day')} of data that landing deletes")
        out.append(f"{SIZES[o['size']][0]} at {o['credits']:g} credits, {o['credits'] - inputs.credit_cap:.1f} over your cap, "
                   f"would {' and '.join(gain)}.")
    stuck = [p for p in best["products"] if p["stays_wrong"]]
    if stuck:
        out.append(f"{_labels(stuck)} stay{'s' if len(stuck) == 1 else ''} wrong in part or in full, because some of the data cannot be rebuilt.")
    if a.oldest_kept:
        if a.oldest_kept > inputs.bad_from:
            gone = min(a.oldest_kept - timedelta(days=1), inputs.bad_to)
            out.append(f"{_days(inputs.bad_from, gone)}: landing has deleted this by the time the repair reads it. Only a resend from the source can fix it.")
        elif best["jobs"]:
            until = inputs.bad_from + timedelta(days=inputs.keep_days)
            out.append(f"Landing still holds every bad day. {_d(inputs.bad_from)} is deleted after {_d(until)}, so it must be read by then.")
    before = loaded_through(inputs.start, (inputs.night_from, inputs.night_to))
    if a.last_day > before and any(s.span and s.span[1] == a.last_day for s in a.steps.values()):
        out.append(f"The nightly load adds {_days(before + timedelta(days=1), a.last_day)} while the repair runs. "
                   "Tables that sum over past days get that day wrong, so it is repaired too.")
    if a.untouched:
        out.append(f"{_plural(len(a.untouched), 'table')} downstream never {'reads' if len(a.untouched) == 1 else 'read'} "
                   f"{'the bad rows' if inputs.column == EVERY_ROW else inputs.column} and {'is' if len(a.untouched) == 1 else 'are'} left alone.")
    return out


def _headline(inputs: Inputs, a: Assessment, best: dict) -> str:
    if not a.steps:
        return f"Nothing needs a repair: no table reads {inputs.column} from {inputs.source}."
    todo = [s for s in a.steps.values() if s.action != "by_hand"]
    by_hand = len(a.steps) - len(todo)
    if a.oldest_kept and a.oldest_kept > inputs.bad_to:
        return (f"A rerun cannot fix this. Ask for a resend of {_days(inputs.bad_from, inputs.bad_to)} first: "
                "landing no longer holds what the repair needs.")
    if not todo:
        worst = next(iter(a.steps.values()))
        return f"A rerun cannot fix this. {worst.model.name}: {worst.why[0]}."
    start = best["jobs"][0].start
    cost = f"{best['credits']:g} credits, done {_when(best['end'])}"
    lost = ""
    if a.oldest_kept and a.oldest_kept > inputs.bad_from:
        lost = f" {_days(inputs.bad_from, a.oldest_kept - timedelta(days=1))} cannot be repaired: landing has deleted the data."
    if best["over_cap"]:
        return f"No size fits your cap of {inputs.credit_cap:g} credits. {SIZES[best['size']][0]} is the cheapest: {cost}.{lost}"
    text = f"Repair {_plural(len(todo), 'table')} from {_when(start)} on {_sized(best['size'])} warehouse: {cost}.{lost}"
    if by_hand:
        text += f" {_plural(by_hand, 'table')} cannot be rerun."
    return text


def habit_work(project: Project, inputs: Inputs, uid: str, full: bool) -> dict[str, tuple[int, bool]]:
    days = (inputs.bad_to - inputs.bad_from).days + 1
    if full:
        days = min(inputs.keep_days or inputs.history_days, inputs.history_days)
    return {m.uid: (days, not full and m.kind == "incremental") for m in downstream(project, uid) if m.kind in ("table", "incremental")}


def decide(project: Project, inputs: Inputs, start: datetime, seen: dict | None = None) -> tuple[list[dict], dict]:
    seen = {} if seen is None else seen
    options = [_settle(project, inputs, start, size, seen) for size in SIZES]
    return options, _choose(options)


def _starts(project: Project, inputs: Inputs, seen: dict) -> list[dict]:
    clock = time(inputs.start.hour, inputs.start.minute)
    saturday = inputs.today + timedelta(days=(5 - inputs.today.weekday()) % 7)
    out = []
    for day in sorted({inputs.today, inputs.today + timedelta(days=1), saturday, inputs.start.date()}):
        start = datetime.combine(day, clock)
        best = decide(project, inputs, start, seen)[1]
        out.append({
            "start": start.isoformat(timespec="minutes"), "chosen": start == inputs.start, "size": SIZES[best["size"]][0],
            "credits": best["credits"], "late": [p["label"] for p in _late(best["products"])],
            "incomplete": [p["label"] for p in best["products"] if p["stays_wrong"]],
            "lost_days": best["lost_days"],
        })
    return out


def _lost_days(a: Assessment, inputs: Inputs) -> int:
    return min(max(0, (a.oldest_kept - inputs.bad_from).days), (inputs.bad_to - inputs.bad_from).days + 1) if a.oldest_kept else 0


def split_days(step: Step, job: Job) -> list[tuple]:
    if not step.span:
        return []
    if len(job.parts) == 1:
        return [(step.span[0], step.span[1], job.parts[0])]
    out, lo = [], step.span[0]
    for p in job.parts:
        out.append((lo, lo + timedelta(days=p.units - 1), p))
        lo += timedelta(days=p.units)
    return out


def _span_json(value):
    return [value[0].isoformat(), value[1].isoformat()] if isinstance(value, tuple) else value


def make_plan(project: Project, inputs: Inputs) -> dict:
    seen: dict = {}
    options, best = decide(project, inputs, inputs.start, seen)
    a = best["assessment"]
    source = _source(project, inputs)
    times = {j.name: j for j in best["jobs"]}
    ordered = [a.steps[j.name] for j in best["jobs"]] + [s for s in a.steps.values() if s.action == "by_hand"]
    steps = []
    for s in ordered:
        job = times.get(s.model.uid)
        parts = split_days(s, job) if job else []
        s.sql = _statements(s, inputs.start.date(), [(lo, hi) for lo, hi, _ in parts]) if job else []
        steps.append({
            "id": s.model.uid, "model": s.model.name, "action": s.action, "days": s.days, "why": s.why, "sql": s.sql,
            "loads": s.model.strategy if s.model.kind == "incremental" else s.model.kind,
            "day_from": s.span and s.span[0].isoformat(), "day_to": s.span and s.span[1].isoformat(),
            "bucket": s.span and s.span[2], "still_wrong": _span_json(s.still_wrong),
            "minutes": round(job.minutes) if job else 0, "fixed": s.model.fixed, "per_day": s.model.per_day, "start": job and job.start.isoformat(timespec="minutes"),
            "end": job and job.end.isoformat(timespec="minutes"), "too_long": bool(job and job.too_long),
            "parts": [{"from": lo.isoformat(), "to": hi.isoformat(), "start": p.start.isoformat(timespec="minutes"),
                       "end": p.end.isoformat(timespec="minutes")} for lo, hi, p in parts],
            "reads": [project.models[i].name if i in project.models else project.sources[i].name for i in s.model.inputs
                      if i in project.models or i in project.sources],
            "timed": s.model.timed,
        })
    habits = []
    for key, full in (("bad_days", False), ("full_refresh", True)):
        run = _run(project, habit_work(project, inputs, source.uid, full), inputs, inputs.start, best["size"])
        habits.append({"plan": key, "credits": run["credits"], "end": run["end"].isoformat(timespec="minutes"), "tables": len(run["jobs"])})
    warnings = []
    if any(not s.model.timed for s in a.steps.values()):
        warnings.append("Some models have no run times. They count as 1 minute plus 1 minute per day at Small. Upload run_results.json too.")
    if any(j.too_long for j in best["jobs"]):
        warnings.append("At least one job is longer than the time between two nightly loads. Split it by date before you run it.")
    return {
        "headline": _headline(inputs, a, best), "reasons": _reasons(inputs, a, options, best) if a.steps else [], "warnings": warnings,
        "advice": {
            "size": best["size"], "size_name": SIZES[best["size"]][0], "credits": best["credits"], "over_cap": best["over_cap"],
            "dollars": round(best["credits"] * inputs.dollars_per_credit), "hours": round(best["minutes"] / 60, 2),
            "rate": SIZES[best["size"]][1], "late": len(_late(best["products"])),
            "start": inputs.start.isoformat(timespec="minutes"), "end": best["end"].isoformat(timespec="minutes"),
        },
        "options": [{
            "size": o["size"], "name": SIZES[o["size"]][0], "credits": o["credits"], "end": o["end"].isoformat(timespec="minutes"),
            "late": [p["label"] for p in _late(o["products"])], "over_cap": o["over_cap"], "chosen": o is best} for o in options],
        "starts": _starts(project, inputs, seen), "steps": steps, "views": a.views, "products": best["products"], "habits": habits,
        "untouched": [{"model": m.name, "reads": [project.models[i].name for i in m.inputs if i in project.models]} for m in a.untouched],
        "landing": {"oldest_kept": a.oldest_kept and a.oldest_kept.isoformat(), "lost_days": best["lost_days"]},
        "loaded_through": a.last_day.isoformat(),
        "runbook": _runbook(inputs, best, steps),
    }


def _runbook(inputs: Inputs, best: dict, steps: list[dict]) -> str:
    lines = [
        f"-- Repair of {inputs.source}.{inputs.column}, bad from {inputs.bad_from} to {inputs.bad_to}",
        f"-- Start {_when(inputs.start)}, warehouse size {SIZES[best['size']][0]}, about {best['credits']:g} credits",
        "-- Before step 1: merge the fix for the bad column, and check that the source sends it correctly now.",
    ]
    for n, s in enumerate(steps, 1):
        lines += ["", f"-- {n}. {s['model']}" + (f", {s['minutes']} min" if s["sql"] else ": BY HAND")]
        lines += [f"--    {w}" for w in s["why"]]
        lines += [q + ";" for q in s["sql"]]
    return "\n".join(lines) + "\n"
