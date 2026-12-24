"""What the four pipeline languages have in common: commands, steps, units (a job or a stage) and one drilled run.

Answers have three values. True and False are certain, None means the file does not say.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field

from .errors import ReadError

GATES = {
    "tests": "Tests",
    "code": "Code scan",
    "vulnerability": "Vulnerability scan",
    "approval": "Approval",
}
MOST_SECONDS = 8.0


def names(gates: tuple[str, ...]) -> str:
    """`Tests, Code scan and Approval`."""
    *first, last = [GATES[g] for g in gates]
    return f"{', '.join(first)} and {last}" if first else last


@dataclass
class Atom:
    """One command, action or task: the smallest thing a run can execute."""

    line: int
    text: str
    argv: tuple[str, ...] = ()
    call: str | None = None
    inputs: dict = field(default_factory=dict)
    id: str = ""  # unit, line and position on the line, so the same command keeps its id when a file is read again


@dataclass
class Control:
    """One place in a file that is meant to stop a bad release."""

    gate: str
    line: int
    tool: str
    stops: bool | None
    why: str
    atom: str | None = None
    unit: str | None = None
    fix: tuple | None = None


@dataclass
class Loss:
    """Where the red result is lost on its way to production."""

    kind: str
    layer: str
    line: int
    text: str
    unit: str | None = None


@dataclass
class Step:
    line: int
    name: str
    script: object = None
    mode: object = None
    call: Atom | None = None
    cond: object = None
    cond_line: int = 0
    tolerate: object = None
    tolerate_line: int = 0
    id: str | None = None
    script_line: int = 0

    @property
    def atoms(self) -> list[Atom]:
        return ([self.call] if self.call else []) + (self.script.atoms if self.script else [])


@dataclass
class Unit:
    id: str
    line: int
    label: str = ""
    needs: list[str] = field(default_factory=list)
    steps: list[Step] = field(default_factory=list)
    cond: object = None
    cond_line: int = 0
    tolerate: object = None
    tolerate_line: int = 0
    environment: str | None = None
    environment_line: int = 0
    stage: str = ""
    extra: dict = field(default_factory=dict)


@dataclass(frozen=True)
class Route:
    """One way to start the pipeline."""

    label: str
    event: str  # push, tag, manual, schedule
    ref: str
    switches: tuple[tuple[str, object], ...] = ()

    @property
    def branch(self) -> str | None:
        return None if self.event == "tag" else self.ref

    @property
    def switch(self) -> dict[str, object]:
        return dict(self.switches)

    @property
    def full_ref(self) -> str:
        return f"refs/tags/{self.ref}" if self.event == "tag" else f"refs/heads/{self.ref}"


def both(a: bool | None, b: bool | None) -> bool | None:
    if a is False or b is False:
        return False
    return True if a and b else None


def either(a: bool | None, b: bool | None) -> bool | None:
    if a or b:
        return True
    return False if a is False and b is False else None


def negate(a: bool | None) -> bool | None:
    return None if a is None else not a


class Clock:
    """Stops a request whose files are built to keep the drill busy, and keeps what was read until the request ends."""

    def __init__(self, seconds: float = MOST_SECONDS):
        self.pipelines: dict[tuple, object] = {}
        self.end = time.monotonic() + seconds

    def check(self) -> None:
        if time.monotonic() > self.end:
            raise ReadError("The files take too long to drill. Send fewer or smaller ones.")


class Run:
    """One run of a pipeline, with at most one control made to fail."""

    def __init__(self, probe: Control | None, clock: Clock | None = None):
        self.probe = probe
        self.clock = clock
        self.fired = False
        self.certain: bool | None = True
        self.ran: dict[str, bool | None] = {}
        self.before_fire: set[str] = set()
        self.units: dict[str, bool | None] = {}  # units that started
        self.results: dict[str, str] = {}
        self.taint: set[str] = set()
        self.loss: Loss | None = None
        self.doubts: list[tuple[int, str]] = []
        self.ignored: dict[str, Loss] = {}  # units that started although something before them was red

    def mark(self, atom: Atom, sure: bool | None = True) -> None:
        if self.clock:
            self.clock.check()
        now = both(self.certain, sure)
        self.ran[atom.id] = either(self.ran.get(atom.id, False), now)
        if not self.fired:
            self.before_fire.add(atom.id)

    def lose(self, kind: str, layer: str, line: int, text: str, unit: str | None = None) -> None:
        if self.loss is None:
            self.loss = Loss(kind, layer, line, text, unit)

    def doubt(self, line: int, text: str) -> None:
        if (line, text) not in self.doubts:
            self.doubts.append((line, text))
