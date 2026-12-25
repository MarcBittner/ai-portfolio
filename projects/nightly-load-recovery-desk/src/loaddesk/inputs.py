"""Reads the three things a reader can bring: the runbook, the run and the row counts."""
import csv
import io
import json
import re
from dataclasses import dataclass, field
from datetime import date, datetime, time
from zoneinfo import ZoneInfo

import yaml

MAX_TASKS = 120
WRITES = ("merge", "replace", "append", "sends")
STATES = {
    "success", "failed", "upstream_failed", "skipped", "running", "queued", "scheduled", "deferred",
    "up_for_retry", "up_for_reschedule", "restarting", "removed", "none",
}
NAME = re.compile(r"[A-Za-z0-9_][\w.\-]{0,199}")
TABLE = re.compile(r"[A-Za-z_]\w*(\.[A-Za-z_]\w*){0,2}")


class InputError(ValueError):
    def __init__(self, where: str, message: str):
        super().__init__(message)
        self.where = where


@dataclass(frozen=True)
class Task:
    name: str
    needs: tuple[str, ...]
    does: str = ""
    writes: str | None = None
    table: str | None = None
    batch_column: str | None = None
    minutes: int | None = None
    owner: str = ""
    recovery: str = ""
    refresh_at: time | None = None
    readers: int = 1


@dataclass(frozen=True)
class Runbook:
    tz: ZoneInfo
    run_date: date
    tasks: dict[str, Task]  # in an order where every task follows what it needs


@dataclass
class TaskRun:
    state: str
    start: datetime | None = None
    end: datetime | None = None
    note: str = ""


@dataclass
class Run:
    dag_id: str = "your_dag"
    logical_date: str = ""
    tasks: dict[str, TaskRun] = field(default_factory=dict)


class _Loader(yaml.SafeLoader):
    def compose_node(self, parent, index):
        if self.check_event(yaml.AliasEvent):
            raise InputError("runbook", "The runbook uses a YAML alias (*name). Write the value out instead.")
        return super().compose_node(parent, index)


def _text(where: str, name: str, key: str, value, limit: int = 400) -> str:
    if value is None:
        return ""
    if isinstance(value, (dict, list)):
        raise InputError(where, f"{name}: {key} must be plain text.")
    return str(value)[:limit]


def _clock(name: str, value) -> time | None:
    if value is None:
        return None
    if isinstance(value, int) and not isinstance(value, bool):
        # YAML 1.1 reads an unquoted 10:30 as the number 630.
        value = f"{value // 60}:{value % 60:02d}"
    try:
        return datetime.strptime(str(value), "%H:%M").time()
    except ValueError:
        raise InputError("runbook", f'{name}: refresh_at must be a time like "08:00", not "{value}".') from None


def _whole(name: str, key: str, value, top: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or not 1 <= value <= top:
        raise InputError("runbook", f'{name}: {key} must be a whole number from 1 to {top}, not "{value}".')
    return value


def _task(name: str, raw) -> Task:
    raw = {} if raw is None else raw
    if not isinstance(raw, dict):
        raise InputError("runbook", f"{name}: expected settings such as needs and writes below the name.")
    known = {"does", "needs", "writes", "table", "batch_column", "minutes", "owner", "recovery", "refresh_at",
             "readers"}
    if extra := [str(k) for k in raw if k not in known]:
        raise InputError("runbook", f'{name}: "{extra[0]}" is not a setting. Known: {", ".join(sorted(known))}.')
    needs = raw.get("needs") or []
    needs = [needs] if isinstance(needs, str) else needs
    if not isinstance(needs, list) or any(not isinstance(n, str) for n in needs):
        raise InputError("runbook", f"{name}: needs must be a list of task names.")
    writes = raw.get("writes")
    if writes is not None and writes not in WRITES:
        raise InputError("runbook", f'{name}: writes must be one of {", ".join(WRITES)}, not "{writes}".')
    for key in ("table", "batch_column"):
        if raw.get(key) is not None and not TABLE.fullmatch(str(raw[key])):
            raise InputError("runbook", f'{name}: {key} "{str(raw[key])[:60]}" is not a plain table or column name.')
    refresh = _clock(name, raw.get("refresh_at"))
    if refresh and writes:
        raise InputError("runbook", f"{name}: a report has refresh_at and no writes. Remove one of the two.")
    minutes, readers = raw.get("minutes"), raw.get("readers")
    return Task(
        name=name, needs=tuple(dict.fromkeys(needs)), writes=writes, refresh_at=refresh,
        table=raw.get("table") and str(raw["table"]), batch_column=raw.get("batch_column") and str(raw["batch_column"]),
        does=_text("runbook", name, "does", raw.get("does")), owner=_text("runbook", name, "owner", raw.get("owner")),
        recovery=_text("runbook", name, "recovery", raw.get("recovery")),
        minutes=None if minutes is None else _whole(name, "minutes", minutes, 720),
        readers=1 if readers is None else _whole(name, "readers", readers, 1_000_000),
    )


def _in_order(tasks: dict[str, Task]) -> dict[str, Task]:
    done: dict[str, Task] = {}
    left = dict(tasks)
    while left:
        ready = [n for n, t in left.items() if all(x in done for x in t.needs)]
        if not ready:
            raise InputError("runbook", f'These tasks wait for each other in a circle: {", ".join(list(left)[:6])}.')
        for n in ready:
            done[n] = left.pop(n)
    return done


def parse_runbook(text: str) -> Runbook:
    if not text.strip():
        raise InputError("runbook", "The runbook is empty. Paste one entry per task.")
    try:
        data = yaml.load(text, Loader=_Loader)
    except yaml.YAMLError as e:
        mark = getattr(e, "problem_mark", None)
        spot = f" near line {mark.line + 1}" if mark else ""
        raise InputError("runbook", f"The runbook is not valid YAML{spot}: {getattr(e, 'problem', None) or 'check it'}."
                         ) from None
    except RecursionError:
        raise InputError("runbook", "The runbook is nested too deeply.") from None
    except ValueError as e:
        if isinstance(e, InputError):
            raise
        raise InputError("runbook", f"The runbook holds a value that cannot be read: {e}.") from None
    if not isinstance(data, dict) or not isinstance(data.get("tasks"), dict) or not data["tasks"]:
        raise InputError("runbook", 'The runbook needs a "tasks:" section with one entry per task.')
    if len(data["tasks"]) > MAX_TASKS:
        raise InputError("runbook", f"The runbook has {len(data['tasks'])} tasks. This desk takes {MAX_TASKS}.")
    zone = str(data.get("timezone") or "UTC")
    try:
        tz = ZoneInfo(zone)
    except (KeyError, ValueError, OSError):
        raise InputError("runbook", f'"{zone[:60]}" is not a time zone. Use a name like America/New_York.') from None
    day = data.get("run_date")
    try:
        day = day.date() if isinstance(day, datetime) else day if isinstance(day, date) else date.fromisoformat(str(day))
    except ValueError:
        raise InputError("runbook", "run_date must be the date the load is for, like 2026-03-17.") from None
    tasks: dict[str, Task] = {}
    for name, raw in data["tasks"].items():
        if not isinstance(name, str) or not NAME.fullmatch(name):
            raise InputError("runbook", f'"{str(name)[:60]}" is not a task name.')
        tasks[name] = _task(name, raw)
    for t in tasks.values():
        for n in t.needs:
            if n not in tasks:
                raise InputError("runbook", f"{t.name} needs '{n}', and no task has that name.")
            if tasks[n].refresh_at:
                raise InputError("runbook", f"{t.name} needs '{n}', which is a report. Nothing can follow a report.")
    return Runbook(tz, day, _in_order(tasks))


def _when(name: str, value) -> datetime | None:
    if value in (None, ""):
        return None
    try:
        at = datetime.fromisoformat(str(value))
    except ValueError:
        raise InputError("run", f'{name}: "{str(value)[:40]}" is not a date and time.') from None
    if at.tzinfo is None:
        raise InputError("run", f"{name}: the time {value} has no zone. Airflow writes +00:00 or Z at the end.")
    return at


# When one task ran as several mapped parts, the worst part speaks for the task.
_WORST = ["failed", "upstream_failed", "running", "queued", "none", "success", "skipped"]


def _simple(state) -> str:
    state = "none" if state is None else str(state)
    if state not in STATES:
        raise InputError("run", f'"{state[:40]}" is not an Airflow task state.')
    if state in ("deferred", "up_for_reschedule", "restarting"):
        return "running"
    if state == "up_for_retry":
        return "failed"
    return "none" if state in ("scheduled", "removed", "queued") else state


def parse_run(text: str) -> Run:
    if not text.strip():
        raise InputError("run", "The run is empty. Paste the answer of the taskInstances address of the Airflow API.")
    try:
        data = json.loads(text)
    except (ValueError, RecursionError) as e:
        spot = f" near line {e.lineno}" if isinstance(e, json.JSONDecodeError) else ""
        raise InputError("run", f"The run is not valid JSON{spot}.") from None
    items = data.get("task_instances") if isinstance(data, dict) else data
    if not isinstance(items, list) or not items:
        raise InputError("run", 'The run needs a list "task_instances" with at least one task.')
    if len(items) > 5000:
        raise InputError("run", "The run has more than 5,000 task instances.")
    run = Run()
    for it in items:
        name = it.get("task_id") if isinstance(it, dict) else None
        if not isinstance(name, str) or not NAME.fullmatch(name):
            raise InputError("run", "Each task instance needs a task_id.")
        note = it.get("note")
        one = TaskRun(_simple(it.get("state")), _when(name, it.get("start_date")), _when(name, it.get("end_date")),
                      str(note)[:400] if note else "")
        if one.start and one.end and one.end < one.start:
            raise InputError("run", f"{name}: it ends before it starts.")
        if isinstance(it.get("dag_id"), str) and NAME.fullmatch(it["dag_id"]):
            run.dag_id = it["dag_id"]
        stamp = it.get("logical_date") or it.get("execution_date")
        if stamp and (at := _when(name, stamp)):
            run.logical_date = at.isoformat()
        if (old := run.tasks.get(name)) is None:
            run.tasks[name] = one
            continue
        old.state = min(old.state, one.state, key=_WORST.index)
        old.start = min(filter(None, (old.start, one.start)), default=None)
        old.end = max(filter(None, (old.end, one.end)), default=None)
        old.note = old.note or one.note
    return run


def parse_rows(text: str) -> dict[str, dict[date, int]]:
    if not text.strip():
        return {}
    reader = csv.reader(io.StringIO(text.strip()))
    rows: dict[str, dict[date, int]] = {}
    try:
        head = [h.strip().lower() for h in next(reader)]
        if head != ["task", "run_date", "rows"]:
            raise InputError("rows", "The first line of the row counts must be: task,run_date,rows")
        for n, line in enumerate(reader, 2):
            if not line:
                continue
            if n > 20_000:
                raise InputError("rows", "The row counts have more than 20,000 lines.")
            try:
                task, day, count = (c.strip() for c in line)
                day, count = date.fromisoformat(day), int(count)
                if count < 0:
                    raise ValueError
            except ValueError:
                raise InputError("rows", f"Line {n} of the row counts should look like: sync_orders,2026-03-17,2013"
                                 ) from None
            rows.setdefault(task, {})[day] = count
    except csv.Error:
        raise InputError("rows", "The row counts are not valid CSV.") from None
    return rows
