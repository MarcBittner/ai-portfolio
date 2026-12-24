"""The whole estate at once: every file drilled, the gaps priced, the week planned."""

from __future__ import annotations

import difflib
from dataclasses import dataclass, field

from .errors import ReadError
from .estate import Estate
from .fixes import Proposal, inspect, propose
from .model import GATES, Clock, names
from .plan import Change, Plan, plan
from .verdict import Cell


@dataclass
class Row:
    name: str
    system: str | None
    cells: dict[str, Cell] = field(default_factory=dict)
    proposals: dict[str, Proposal] = field(default_factory=dict)
    error: str = ""
    error_line: int | None = None


@dataclass
class Board:
    rows: list[Row]
    plan: Plan
    estate: Estate


def drill(files: dict[str, str], estate: Estate, clock: Clock | None = None) -> Board:
    clock = clock or Clock()
    rows = [_row(name, text, estate, clock) for name, text in files.items()]
    changes, releases = [], {}
    for row in rows:
        count = estate.facts(row.name).releases_a_week
        releases[row.name] = count
        shared: dict[object, tuple[str, list[str]]] = {}
        for gate in GATES:
            found = row.proposals.get(gate) or Proposal("by_hand")
            if found.kind != "none":
                # The same new text is the same change, however many gates it repairs.
                key = found.text or found.environment or (gate if row.cells else "unreadable")
                shared.setdefault(key, (found.kind, []))[1].append(gate)
        for kind, gates in shared.values():
            changes.append(Change(row.name, tuple(gates), row.system or "unread", getattr(estate.hours, kind), kind, count))
    return Board(rows, plan(changes, estate.team, releases), estate)


def _row(name: str, text: str, estate: Estate, clock: Clock) -> Row:
    row = Row(name, None)
    try:
        known = estate.known(name)
        pipeline, row.cells = inspect(text, known, clock)
        row.system = pipeline.system
        for gate, cell in row.cells.items():
            row.proposals[gate] = Proposal("none") if cell.status == "holds" else propose(text, gate, known, clock)
    except ReadError as error:
        clock.check()
        row.error, row.error_line, row.cells, row.proposals = str(error), error.line, {}, {}
    except RecursionError:
        row.error, row.cells, row.proposals = "The file is nested too deeply.", {}, {}
    return row


def patch(name: str, path: str, before: str, after: str) -> str:
    """A unified diff that `git apply` takes, in the folder of that repository."""
    old, new = (t if t.endswith("\n") or not t else t + "\n" for t in (before, after))
    lines = difflib.unified_diff(old.splitlines(True), new.splitlines(True), f"a/{path}", f"b/{path}")
    body = "".join(lines)
    return f"# repository: {name}\n{body}" if body else ""


def headline(board: Board) -> dict:
    cells = [c for r in board.rows for c in r.cells.values()]
    return {
        "gates": len(board.rows) * len(GATES),
        "on_paper": sum(bool(c.controls) for c in cells),
        "hold": sum(c.status == "holds" for c in cells),
        "pipelines": len(board.rows),
        "releases": sum(board.estate.facts(r.name).releases_a_week for r in board.rows),
        "sound": sum(bool(r.cells) and all(c.status == "holds" for c in r.cells.values()) for r in board.rows),
    }


def named(change: Change) -> str:
    return names(change.gates)


def note(board: Board) -> str:
    """The message for the teams, ready to paste."""
    top = headline(board)
    lines = [f"Release gates this week: {top['hold']} of {top['gates']} stop a bad release.", ""]
    words = {"now": "Required from today", "after": "Required once this week's changes are merged", "not_yet": "Not required yet"}
    for decision, title in words.items():
        for advice in [a for a in board.plan.gates if a.decision == decision]:
            lines.append(f"{title}: {GATES[advice.gate]}. {advice.reason}")
    if board.plan.work:
        lines += ["", "Changes this week:"]
        for change, who in board.plan.work.items():
            facts = board.estate.facts(change.pipeline)
            lines.append(f"- {change.pipeline} ({facts.team}), {named(change)}: {who}, {change.hours:g} h")
        lines += ["", "The hours cover the pipeline change. The old findings a scan will then stop on are extra work."]
    if board.plan.left:
        lines += ["", "Known and left open:"]
        lines += [f"- {c.pipeline}, {named(c)}: {c.hours:g} h, {c.releases} releases a week" for c in board.plan.left]
    return "\n".join(lines) + "\n"


