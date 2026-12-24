"""Who may sign off alone, and where the practice lead's hours go. Pure functions of the log and the settings."""
import hashlib
import math
from collections import Counter
from datetime import timedelta

from .criteria import CRITERIA, READ_MINUTES, STAGE_NAMES, STAGES
from .models import Board, Cell, Outcome, Plan, Read, Row, Session, Settings, Speed

WINDOW_DAYS = 56
MIN_READS = 4
MIN_FLAWS = 2
CONFIRM_BAR = 0.7
SAMPLE_ONE_IN = 5
SESSION_MINUTES = 60
STATE_NAMES = {"solo": "Signs off alone", "paired": "Paired", "hold": "Hold", "unproven": "Unproven",
               "empty": "No work"}


class Refused(Exception):
    """The request makes sense but the state of the log does not allow it."""


def count(n: int, noun: str) -> str:
    return f"{n} {noun}" if n == 1 else f"{n} {noun}s"


def hours(minutes: float) -> str:
    return f"{minutes / 60:.2f}".rstrip("0").rstrip(".") + " h"


def names(flags) -> str:
    return ", ".join(CRITERIA[f].name.lower() for f in flags)


def in_window(rows: list[Row]) -> list[Row]:
    if not rows:
        return []
    start = max(r.date for r in rows) - timedelta(days=WINDOW_DAYS)
    return [r for r in rows if r.date >= start]


def judge(group: str, stage: str, rows: list[Row], s: Settings) -> Cell:
    """`rows` are this cell's rows inside the window, oldest first."""
    read = [r for r in rows if r.lead_flags is not None and r.second_flags is not None]
    real = [r for r in read if r.status != "practice"]
    due = [r for r in rows if r.status == "due"]
    flaws = sum(len(r.second_flags) for r in read)
    caught = sum(len(set(r.second_flags) & set(r.lead_flags)) for r in read)
    flagged = sum(len(r.lead_flags) for r in read)
    missed = Counter(f for r in read for f in r.second_flags if f not in r.lead_flags)
    c = Cell(group=group, stage=stage, state="empty", reason="No work at this stage in the last eight weeks.",
             next_step="", reads=len(real), flaws=flaws, caught=caught,
             catch_rate=caught / flaws if flaws else None, confirm_rate=caught / flagged if flagged else None,
             missed=dict(missed.most_common()), due=len(due), open_due=sum(r.second_flags is None for r in due))
    if not rows:
        return c

    def critical(r: Row) -> list[str]:
        return [f for f in r.second_flags if f in s.critical and f not in r.lead_flags]

    last = real[-MIN_READS:]
    at = max((i for i, r in enumerate(last) if critical(r)), default=None)
    if at is not None:
        clean = len(last) - 1 - at
        c.state = "hold"
        c.reason = f"The lead passed {last[at].work_id} with a critical flaw: {names(critical(last[at]))}."
        c.next_step = f"{count(MIN_READS - clean, 'more read')} with no critical miss {'ends' if clean == 3 else 'end'} the hold."
    elif len(real) < MIN_READS:
        c.state = "unproven"
        c.reason = f"Only {len(real)} of the {MIN_READS} double reads needed to judge."
        c.next_step = f"Read {count(MIN_READS - len(real), 'more piece')} from this group yourself."
    elif flaws < MIN_FLAWS:
        c.state = "unproven"
        c.reason = (f"{count(len(real), 'read')}, {count(flaws, 'flaw')} to catch. "
                    "Agreeing on sound work does not show the lead can spot a flaw.")
        c.next_step = "Give the lead a practice piece with planted flaws."
    elif caught < s.catch_bar * flaws - 1e-9:
        more = 0
        while caught + more < s.catch_bar * (flaws + more) - 1e-9 and more < 99:
            more += 1
        c.state = "paired"
        c.reason = f"Caught {caught} of {flaws} flaws, {round(100 * caught / flaws)}%. The bar is {s.catch_bar:.0%}."
        c.next_step = (f"{count(more, 'more flaw')} caught with none missed reaches the bar." if more < 99 else
                       "With a bar of 100%, a missed flaw has to leave the eight-week window first.")
    elif caught < CONFIRM_BAR * flagged - 1e-9:
        c.state = "paired"
        c.reason = f"Sends back sound work: only {caught} of {flagged} flags were real flaws."
        c.next_step = f"At least {CONFIRM_BAR:.0%} of flags must be confirmed. Agree what is good enough."
    else:
        c.state = "solo"
        c.reason = f"Caught {caught} of {flaws} flaws in {count(len(real), 'read')}, no critical miss in the last four."
        c.next_step = f"You read about 1 in {SAMPLE_ONE_IN}. One critical miss brings the sign-off back to you."
    return c


def group_names(rows: list[Row]) -> list[str]:
    return list(dict.fromkeys(r.group for r in rows))


def cells(rows: list[Row], s: Settings) -> dict[str, dict[str, Cell]]:
    recent = sorted(in_window(rows), key=lambda r: r.date)
    return {g: {st: judge(g, st, [r for r in recent if r.group == g and r.stage == st], s) for st in STAGES}
            for g in group_names(rows)}


def speed(rows: list[Row]) -> Speed | None:
    timed = [r for r in rows if r.baseline_days and r.signoff_days is not None]
    if not timed:
        return None
    base = sum(r.baseline_days for r in timed)
    signed = sum(r.signoff_days for r in timed)
    rework = sum(r.rework_days or 0 for r in timed)
    return Speed(pieces=len(timed), at_signoff=round(100 * (1 - signed / base)),
                 after_rework=round(100 * (1 - (signed + rework) / base)))


def draw(work_id: str) -> int:
    """A fixed number per piece, so nobody, the lead included, can choose which pieces are read."""
    return int.from_bytes(hashlib.sha256(work_id.encode()).digest()[:8])


def needed(cell: Cell, due: list[Row]) -> list[Row]:
    """Pieces that still need a second read before they go out."""
    if cell.state == "solo":
        chosen = [r for r in due if draw(r.work_id) % SAMPLE_ONE_IN == 0]
    elif cell.state == "paired":
        chosen = sorted(due, key=lambda r: draw(r.work_id))[:math.ceil(len(due) / 2)]
    else:
        chosen = due
    return [r for r in chosen if r.second_flags is None]


WHY = {"solo": "1-in-5 sample", "hold": "on hold, every piece", "unproven": "needed to judge the lead",
       "paired": "paired, half the pieces"}
ORDER = {"solo": 0, "hold": 1, "paired": 2, "unproven": 3}


def allocate(rows: list[Row], grid: dict[str, dict[str, Cell]], s: Settings, coaching_minutes: float) -> dict:
    due = [r for r in in_window(rows) if r.status == "due"]
    work = [(cell, r) for by_stage in grid.values() for cell in by_stage.values()
            for r in needed(cell, [d for d in due if d.group == cell.group and d.stage == cell.stage])]
    # Samples first because they keep a handover honest, then early stages: a flaw there is built into all that follows.
    work.sort(key=lambda w: (w[0].state != "solo", STAGES.index(w[0].stage), ORDER[w[0].state], w[0].group))
    used = sum(READ_MINUTES[r.stage] for r in due if r.second_flags is not None)
    peer = {g: s.peer_hours * 60 for g in grid}
    left = s.hours * 60 - coaching_minutes - used
    mine, peers, waiting = [], [], []
    for cell, r in work:
        m = READ_MINUTES[cell.stage]
        item = Read(work_id=r.work_id, title=r.title, group=cell.group, stage=cell.stage, minutes=m,
                    why=WHY[cell.state], lead_ready=r.lead_flags is not None)
        # Held, unproven and sampled pieces are the evidence for a decision, so they are never passed on.
        able = [g for g in grid if g != cell.group and grid[g][cell.stage].state == "solo" and peer[g] >= m]
        if cell.state == "paired" and able:
            item.reader = max(able, key=lambda g: peer[g])
            peer[item.reader] -= m
            peers.append(item)
        elif m <= left:
            left -= m
            mine.append(item)
        else:
            waiting.append(item)
    return {"reads": mine, "peer_reads": peers, "waiting": waiting, "used": used, "left": max(left, 0)}


def make_plan(rows: list[Row], grid: dict[str, dict[str, Cell]], s: Settings) -> Plan:
    reserve = s.coaching_hours * 60
    a = allocate(rows, grid, s, reserve)
    due = [r for r in in_window(rows) if r.status == "due"]
    sessions = []
    for by_stage in grid.values():
        for cell in by_stage.values():
            if cell.state not in ("hold", "paired"):
                continue
            here = [d for d in due if d.group == cell.group and d.stage == cell.stage]
            released = needed(cell.model_copy(update={"state": "solo"}), here)
            back = (len(needed(cell, here)) - len(released)) * READ_MINUTES[cell.stage]
            critical = [f for f in cell.missed if f in s.critical]
            focus = next(iter(critical or cell.missed), "")
            if back > 0:
                sessions.append(Session(
                    group=cell.group, stage=cell.stage, focus=focus, minutes_back=back,
                    why=CRITERIA[focus].ask if focus else "Compare three pieces you both read. What is good enough?"))
    sessions.sort(key=lambda x: (-x.minutes_back, STAGES.index(x.stage), x.group))
    fit = int((reserve + a["left"]) // SESSION_MINUTES)
    waits = Counter((w.group, w.stage) for w in a["waiting"])
    stop = [f"{g}, {STAGE_NAMES[st]}: start no new AI drafts until {'this piece is' if n == 1 else f'these {n} are'} read."
            for (g, st), n in waits.most_common()]
    return Plan(
        used_minutes=a["used"], reading_budget=max(0, round(s.hours * 60 - reserve)), reads=a["reads"],
        peer_reads=a["peer_reads"], waiting=a["waiting"], waiting_minutes=sum(w.minutes for w in a["waiting"]),
        waiting_without_coaching=len(allocate(rows, grid, s, 0)["waiting"]), coaching=sessions[:fit], stop=stop)


def headline(grid: dict[str, dict[str, Cell]], plan: Plan) -> str:
    live = [c for by_stage in grid.values() for c in by_stage.values() if c.state != "empty"]
    if not live:
        return "The log has no work products yet."
    solo = sum(c.state == "solo" for c in live)
    held = sum(c.state == "hold" for c in live)
    text = f"{solo} of {len(live)} sign-offs can be with the team leads this week. {held} {'is' if held == 1 else 'are'} on hold."
    if plan.waiting:
        return f"{text} Your hours do not cover the reading: {count(len(plan.waiting), 'piece')} will wait."
    return f"{text} Your hours cover the reading."


def trap(grid: dict[str, dict[str, Cell]], speeds: dict[str, Speed | None]) -> str:
    timed = {g: v for g, v in speeds.items() if v}
    if not timed:
        return ""
    g = max(timed, key=lambda x: timed[x].at_signoff)
    v = timed[g]
    held = [STAGE_NAMES[c.stage].lower() for c in grid[g].values() if c.state == "hold"]
    if not held or v.at_signoff - v.after_rework < 10:
        return ""
    return (f"{g} looks fastest: {v.at_signoff}% less time to sign-off. Count the rework that came back and it is "
            f"{v.after_rework}%. The lead is passing critical flaws in {' and '.join(held)}.")


def sponsor(rows: list[Row], grid: dict[str, dict[str, Cell]], s: Settings) -> str:
    recent = in_window(rows)
    live = [c for by_stage in grid.values() for c in by_stage.values() if c.state != "empty"]
    if not live:
        return ""
    solo = sum(c.state == "solo" for c in live)
    parts = [f"Handover: team leads sign off alone in {solo} of {len(live)} group and stage pairs."]
    v = speed(recent)
    if v:
        change = f"{abs(v.after_rework)}% {'shorter' if v.after_rework >= 0 else 'longer'}"
        parts.append(f"Cycle time: {change} than before the new process, with rework counted "
                     f"({v.at_signoff}% at first sign-off), over {count(v.pieces, 'piece')}.")
    read = [r for r in recent if r.status != "practice" and r.lead_flags is not None and r.second_flags is not None]
    if read:
        miss = sum(any(f in s.critical and f not in r.lead_flags for f in r.second_flags) for r in read)
        parts.append(f"Quality: {miss} of {len(read)} double-read pieces had a critical flaw the lead had passed.")
    return " ".join(parts)


def board(rows: list[Row], s: Settings) -> Board:
    grid = cells(rows, s)
    plan = make_plan(rows, grid, s)
    recent = in_window(rows)
    speeds = {g: speed([r for r in recent if r.group == g]) for g in grid}
    return Board(as_of=max((r.date for r in rows), default=None), groups=list(grid), cells=grid, speed=speeds, plan=plan,
                 headline=headline(grid, plan), trap=trap(grid, speeds), sponsor=sponsor(rows, grid, s))


def record(rows: list[Row], work_id: str, flags: list[str], s: Settings) -> tuple[list[Row], Outcome]:
    row = next((r for r in rows if r.work_id == work_id and r.status == "due"), None)
    if row is None:
        raise Refused(f"No piece {work_id} is due this week")
    if row.second_flags is not None:
        raise Refused(f"Your read of {work_id} is already recorded")
    if row.lead_flags is None:
        raise Refused(f"The lead has not read {work_id} yet, so there is nothing to compare")
    done = Row.model_validate(row.model_dump() | {"second_flags": flags})
    missed = [f for f in done.second_flags if f not in done.lead_flags]
    # Recorded last, so "the last four reads" follows the order in which they were made.
    return [r for r in rows if r is not row] + [done], Outcome(
        work_id=work_id, lead_flags=done.lead_flags, second_flags=done.second_flags, missed=missed,
        critical_missed=[f for f in missed if f in s.critical],
        false_alarms=[f for f in done.lead_flags if f not in done.second_flags])


def changes(before: Board, after: Board) -> list[str]:
    out = []
    for g in after.groups:
        for st in STAGES:
            old = before.cells.get(g, {}).get(st)
            new = after.cells[g][st]
            if old and old.state != new.state:
                out.append(f"{g}, {STAGE_NAMES[st]}: {STATE_NAMES[old.state]} → {STATE_NAMES[new.state]}. {new.reason}")
    b, a = before.plan, after.plan
    lost = sum(r.minutes for r in b.peer_reads) - sum(r.minutes for r in a.peer_reads)
    if lost > 0:
        out.append(f"Peer readers cover {hours(lost)} less.")
    elif lost < 0:
        out.append(f"Peer readers cover {hours(-lost)} more.")
    if len(a.waiting) != len(b.waiting):
        out.append(f"Pieces that wait: {len(b.waiting)} → {len(a.waiting)}.")
    return out
