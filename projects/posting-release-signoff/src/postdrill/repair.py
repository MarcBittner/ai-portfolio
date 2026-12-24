"""Looks for the smallest set of known edits that passes every order. Each candidate is drilled, never assumed."""
import re
import time
from collections.abc import Callable
from dataclasses import dataclass
from itertools import combinations, pairwise

from .engine import DrillError, Result, Schedule, drill, run
from .release import Release, ReleaseError, bare, parse

SECONDS = 20.0
WRITES = re.compile(r"^(?:INSERT(?: OR \w+)?|REPLACE) INTO\s+(\w+)|^UPDATE(?: OR \w+)?\s+(\w+)|^DELETE FROM\s+(\w+)",
                    re.IGNORECASE)
MAKES = re.compile(r"^CREATE\s+(?:UNIQUE\s+)?(?:INDEX|TABLE)\s+(?:IF NOT EXISTS\s+)?(\w+)", re.IGNORECASE)
DROPS = re.compile(r"^DROP\s+(?:INDEX|TABLE)\s+(?:IF EXISTS\s+)?(\w+)", re.IGNORECASE)


@dataclass(frozen=True)
class Edit:
    title: str
    why: str
    apply: Callable[[Release], Release | None]


def table(sql: str) -> str:
    m = WRITES.match(" ".join(bare(sql).split()))
    return next((g.lower() for g in m.groups() if g), "") if m else ""


def join(parts: list[str]) -> str:
    return "\n".join(parts)


def keep_old_objects(r: Release) -> Release | None:
    """Drops go to a later release, and the rollback no longer has to build them again."""
    migrate, dropped = [], set()
    for sql in r.script("migrate"):
        m = DROPS.match(bare(sql))
        if m:
            dropped.add(m.group(1).lower())
        else:
            migrate.append(sql)
    if not dropped:
        return None
    rollback = [s for s in r.script("rollback")
                if not ((m := MAKES.match(bare(s))) and m.group(1).lower() in dropped)]
    return r.with_body(migrate=join(migrate), rollback=join(rollback))


def share_the_check(r: Release) -> Release | None:
    """The new version uses the old version's own guarded write instead of its plain one."""
    old = r.handler("old")
    guards = {table(a.sql): (a.sql, b.sql) for a, b in pairwise(old)
              if a.kind == "sql" and b.kind == "skip_unchanged" and table(a.sql)}
    new, out, hit = r.handler("new"), [], False
    for i, s in enumerate(new):
        guarded = i + 1 < len(new) and new[i + 1].kind == "skip_unchanged"
        pair = guards.get(table(s.sql)) if s.kind == "sql" and not guarded else None
        if pair and bare(s.sql).upper().startswith("INSERT"):
            out += pair
            hit = True
        else:
            out.append(s.sql)
    return r.with_body(new=join(out)) if hit else None


def announce_inside(r: Release) -> Release | None:
    """The old version's outbox row, written before the new version commits."""
    row = next((s.sql for s in r.handler("old") if s.kind == "sql" and table(s.sql) == "outbox"), None)
    new = r.handler("new")
    if not row or any(s.kind == "sql" and table(s.sql) == "outbox" for s in new):
        return None
    last = max((i for i, s in enumerate(new) if s.kind == "commit"), default=None)
    if last is None:
        return None
    parts = [s.sql for s in new]
    return r.with_body(new=join([*parts[:last], row, *parts[last:]]))


def key_with_institution(r: Release) -> Release | None:
    """New tables keyed by event_id alone get tenant_id in the key and in every insert."""
    single = re.compile(r"\bevent_id\s+(\w+)(?:\s+NOT\s+NULL)?\s+PRIMARY\s+KEY", re.IGNORECASE)
    fixed, migrate = set(), []
    for sql in r.script("migrate"):
        m = MAKES.match(bare(sql))
        if m and single.search(sql) and "tenant_id" not in sql.lower():
            fixed.add(m.group(1).lower())
            sql = single.sub(r"tenant_id TEXT NOT NULL, event_id \1 NOT NULL", sql)
            sql = re.sub(r"\)\s*;$", ", PRIMARY KEY (tenant_id, event_id));", sql)
        migrate.append(sql)
    if not fixed:
        return None
    new = []
    for s in r.handler("new"):
        sql = s.sql
        if s.kind == "sql" and table(sql) in fixed:
            sql = re.sub(r"\(\s*event_id\b", "(tenant_id, event_id", sql, count=1, flags=re.IGNORECASE)
            sql = re.sub(r"\(\s*:event_id\b", "(:tenant_id, :event_id", sql, count=1, flags=re.IGNORECASE)
        new.append(sql)
    return r.with_body(migrate=join(migrate), new=join(new))


EDITS = (
    Edit("Leave the old version's index and tables in place",
         "The drop moves to a later release, when no old instance can run or come back.", keep_old_objects),
    Edit("Make the new version check the record the old version checks",
         "Whichever version sees the deposit second finds what the other one posted.", share_the_check),
    Edit("Write the announcement inside the posting transaction",
         "If the instance dies after COMMIT, the outbox row is still sent. PUBLISH stays as the fast path.",
         announce_inside),
    Edit("Put the institution in the new key",
         "Two institutions can use the same deposit number.", key_with_institution),
)


def purpose(r: Release) -> set[str]:
    """What the new version does: the tables it writes and whether it publishes at once."""
    new = r.handler("new")
    return {table(s.sql) for s in new if s.kind == "sql" and table(s.sql)} | {s.kind for s in new
                                                                              if s.kind == "publish"}


def by_rules(r: Release, seconds: float = SECONDS) -> tuple[Release, list[Edit], Result] | None:
    deadline = time.monotonic() + seconds
    killers: list[Schedule] = []  # orders that broke an earlier candidate usually break the next one at once
    for size in range(1, len(EDITS) + 1):
        for chosen in combinations(EDITS, size):
            candidate: Release | None = r
            for edit in chosen:
                candidate = edit.apply(candidate) if candidate else None
            if not candidate:
                continue
            try:
                if any(run(candidate, s, deadline=deadline).failed for s in killers):
                    continue
                result = drill(candidate, stop_at_first=True, deadline=deadline)
            except DrillError as e:
                if time.monotonic() > deadline:
                    raise DrillError("The search for a repair ran out of time. Try again in a moment.") from e
                continue
            if result.passes():
                return candidate, list(chosen), result
            killers += [s for cells in result.examples.values() for reqs in cells.values() for s in reqs.values()][:1]
    return None


def check_proposal(r: Release, parts: dict) -> tuple[Release | None, Result | None, str]:
    """A proposal may change only the three sections of this release, must keep its purpose, and must pass."""
    if not isinstance(parts, dict) or not all(isinstance(parts.get(k), str) for k in ("migrate", "new", "rollback")):
        return None, None, "it did not contain the three sections"
    if any(re.search(r"^--\s*@", parts[k], re.MULTILINE) for k in ("migrate", "new", "rollback")):
        return None, None, "it tried to add sections"
    try:
        candidate = parse(r.with_body(**{k: parts[k].strip() for k in ("migrate", "new", "rollback")}).text())
        left_out = purpose(r) - purpose(candidate)
        if left_out:
            return None, None, f"it dropped part of the release: {', '.join(sorted(left_out))}"
        result = drill(candidate)
    except (ReleaseError, DrillError) as e:
        return None, None, f"it does not run: {e}"
    if not result.passes():
        bad = sum(t.failed for ways in result.plans.values() for t in ways.values())
        first = next(result.titles()[k] for reqs in result.requirements.values() for k, t in reqs.items() if t.failed)
        return None, None, f"it still fails {bad} orders ({first})"
    return candidate, result, ""
