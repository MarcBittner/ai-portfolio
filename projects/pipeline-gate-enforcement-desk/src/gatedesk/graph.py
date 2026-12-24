"""A pipeline as jobs or stages that wait for each other, and what is shared by the systems built that way."""

from __future__ import annotations

import re
from dataclasses import dataclass

from . import catalog, expr, shell
from .errors import ReadError
from .model import Atom, Clock, Control, Loss, Route, Run, Step, Unit, both

MOST_UNITS = 150
MOST_ATOMS = 1500


@dataclass(frozen=True)
class Known:
    """What the file cannot say. It comes from estate.yaml."""

    protected: tuple[str, ...] = ()
    commands: tuple[tuple[str, tuple[str, ...]], ...] = ()
    production: tuple[str, ...] = ()


@dataclass(frozen=True)
class Unread:
    line: int
    text: str
    could_approve: bool = False


class Pipeline:
    system = ""
    label = ""
    known: Known

    def __init__(self, text: str, known: Known):
        self.text = text
        self.known = known
        self._graphs: dict = {}

    def routes(self) -> list[Route]:
        raise NotImplementedError

    def build(self, route: Route | None):
        raise NotImplementedError

    def key(self, route: Route):
        """Routes with the same key give the same graph."""
        return None

    def graph(self, route: Route):
        key = self.key(route)
        if key not in self._graphs:
            self._graphs[key] = self.build(route)
        return self._graphs[key]


class Graph:
    """Units in the order they can run, the gates in them, and the commands that change production."""

    def __init__(self, units: list[Unit], system: str, known: Known, unread: list[Unread]):
        if len(units) > MOST_UNITS:
            raise ReadError(f"The file has more than {MOST_UNITS} jobs.")
        self.units = {u.id: u for u in units}
        self.system, self.known, self.unread = system, known, unread
        self.assumed = False
        self.sort()
        self.number()
        self.controls: list[Control] = []
        self.find_controls()
        self.production: dict[str, tuple[Atom, Unit]] = {}
        self.find_production()

    def sort(self) -> None:
        ordered, state = {}, {}

        def visit(name: str) -> None:
            if state.get(name) == "done":
                return
            if state.get(name) == "open":
                raise ReadError(f"`{name}` waits for itself.", self.units[name].line)
            state[name] = "open"
            for need in self.units[name].needs:
                if need not in self.units:
                    raise ReadError(f"`{name}` waits for `{need}`, which is not in the file.", self.units[name].line)
                visit(need)
            state[name] = "done"
            ordered[name] = self.units[name]

        for name in list(self.units):
            visit(name)
        self.units = ordered
        self.ancestors: dict[str, set[str]] = {}
        for name, unit in ordered.items():
            self.ancestors[name] = set(unit.needs).union(*(self.ancestors[n] for n in unit.needs))

    def number(self) -> None:
        total = 0
        for unit in self.units.values():
            seen: dict[int, int] = {}
            for step in unit.steps:
                for atom in step.atoms:
                    seen[atom.line] = seen.get(atom.line, 0) + 1
                    atom.id = f"{unit.id}/{atom.line}/{seen[atom.line]}"
                    total += 1
        if total > MOST_ATOMS:
            raise ReadError(f"The file has more than {MOST_ATOMS:,} commands.")

    def find_controls(self) -> None:
        commands = {gate: list(prefixes) for gate, prefixes in self.known.commands}
        for unit in self.units.values():
            for step in unit.steps:
                for atom in step.atoms:
                    found = catalog.control(atom, self.system, commands)
                    if found:
                        self.controls.append(found)
                    elif catalog.suspect(atom):
                        self.unread.append(Unread(atom.line, f"`{atom.text[:60]}` is named like a scan, and the tool does "
                                                             "not know it. Add it under `commands` in estate.yaml."))  # fmt: skip

    def find_production(self) -> None:
        sure, open_ = {}, {}
        gates = {c.atom for c in self.controls}
        for unit in self.units.values():
            named = any(n in (unit.id, unit.label) for n in self.known.production)
            place = catalog.is_prod(unit.environment) if unit.environment else None
            atoms = [a for s in unit.steps for a in s.atoms]
            deploying = [a for a in atoms if catalog.deploys(a)]
            undoes = any(re.search(r"rollout undo|rollback", a.text) for a in atoms)
            if (named or place) and not deploying and not undoes:
                rest = [a for a in atoms if a.id not in gates]
                deploying = rest[-1:] or [self.stand_in(unit)]
            for atom in deploying:
                verdict = True if named else place
                if verdict is None:
                    verdict = catalog.is_prod(atom.text)
                if verdict is None:
                    verdict = catalog.is_prod(f"{unit.id} {unit.label} {unit.stage}")
                if verdict:
                    sure[atom.id] = (atom, unit)
                elif verdict is None:
                    open_[atom.id] = (atom, unit)
        if self.known.production and not any(self.is_named(u) for u in self.units.values()):
            raise ReadError(f"estate.yaml names {', '.join(self.known.production)} as production, "
                            "and the file has no such job.")  # fmt: skip
        self.assumed = not sure and bool(open_)
        self.production = sure or open_

    def is_named(self, unit: Unit) -> bool:
        return any(n in (unit.id, unit.label) for n in self.known.production)

    @staticmethod
    def stand_in(unit: Unit) -> Atom:
        atom = Atom(unit.line, unit.label or unit.id, call=unit.label or unit.id, id=f"{unit.id}/unit")
        unit.steps.append(Step(unit.line, atom.text, call=atom))
        return atom

    def reached(self, run: Run) -> tuple[bool | None, Atom | None, Unit | None]:
        best = (False, None, None)
        for atom, unit in self.production.values():
            got = run.ran.get(atom.id, False)
            if got:
                return True, atom, unit
            if got is None:
                best = (None, atom, unit)
        return best

    def explain(self, run: Run, atom: Atom, unit: Unit) -> Loss:
        """Why the deployment ran in a drill whose job stayed red."""
        probe_unit = self.unit_of(run.probe)
        if run.loss:
            return run.loss
        for name in [unit.id, *self.ancestors[unit.id]]:
            if name in run.ignored:
                return run.ignored[name]
        if atom.id in run.before_fire and (unit.id == probe_unit or unit.id in self.ancestors[probe_unit]):
            return Loss("too_late", "graph", run.probe.line, f"The deployment on line {atom.line} comes first. This gate "
                        "runs when production is already changed.")  # fmt: skip
        return Loss("not_waited", "graph", unit.line, f"`{unit.label or unit.id}` does not wait for "
                    f"`{self.units[probe_unit].label or probe_unit}`.", unit.id)  # fmt: skip

    def unit_of(self, control: Control) -> str:
        return control.unit or control.atom.rsplit("/", 2)[0]

    def ran(self, run: Run, control: Control) -> bool | None:
        return run.units.get(control.unit, False) if control.unit else run.ran.get(control.atom, False)

    def run(self, route: Route, probe: Control | None, clock: Clock | None = None) -> Run:
        raise NotImplementedError

    # Steps inside one job, the same on GitHub and Azure

    def run_steps(self, unit: Unit, run: Run, scope) -> bool | None:
        """True when the job failed."""
        failed: bool | None = False
        for step in unit.steps:
            scope.failed = failed
            starts = scope.starts(step.cond, step.cond_line, run)
            if starts is False:
                continue
            if run.fired and failed and step.cond is not None:
                run.ignored[unit.id] = Loss("condition", "graph", step.cond_line, "The step has a condition that also "
                                            "holds after a failure.", unit.id)  # fmt: skip
            sure, run.certain = run.certain, both(run.certain, starts)
            status = run_step(step, run)
            run.certain = sure
            if starts is None and status == 1:
                status = None
            if status != 0 and step.tolerate is not None:
                tolerated = scope.flag(step.tolerate)
                if tolerated:
                    if run.fired:
                        run.lose("step_continue", "job", step.tolerate_line,
                                 "The step may fail and the job stays green.")  # fmt: skip
                    status = 0
                elif tolerated is None:
                    run.doubt(step.tolerate_line, f"`{step.tolerate}` is not known before the run.")
                    status = None
            if status == 1:
                failed = True
            elif status is None and not failed:
                failed = None
        return failed


def run_step(step: Step, run: Run):
    if step.script is not None:
        return shell.execute(step.script, step.mode, run)
    if step.call is None:
        return 0
    return run_call(step.call, run)


def run_call(atom: Atom, run: Run):
    run.mark(atom)
    probe = run.probe
    if probe and probe.atom == atom.id:
        run.fired = True
        if probe.stops is None:
            run.doubt(probe.line, probe.why)
            return None
        if not probe.stops:
            run.lose("setting" if probe.gate == "approval" else "tool", "tool", probe.line, probe.why)
            return 0
        return 1
    return 0


def block(unit: Unit, run: Run) -> bool:
    """The drill 'nobody approves' on an environment. True when the unit is held back."""
    probe = run.probe
    if not probe or probe.unit != unit.id:
        return False
    run.fired = True
    if probe.stops:
        return True
    run.lose("setting", "tool", probe.line, probe.why)
    return False


def script_of(value, line: int, run_powershell: bool = False):
    """A script from a YAML value, with the right line for each command."""
    text = str(value)
    line = getattr(value, "line", line)
    step = 1 if getattr(value, "literal", False) else 0
    return shell.parse_powershell(text, line, step) if run_powershell else shell.parse(text, line, step)


def branches(text: str, patterns: list[str]) -> list[str]:
    """Branch names worth trying: those the file talks about, and one it does not."""
    found = []
    names = [p for p in patterns if p and not p.startswith("!")]
    main = next((n for n in ("main", "master", "trunk") if n in names), None)
    main = main or next((n for n in ("main", "master", "trunk") if re.search(rf"\b{n}\b", text)), "main")
    for name in [main, *names]:
        name = re.sub(r"\*+", "x", name.removeprefix("refs/heads/"))
        if re.fullmatch(r"[\w./-]{1,40}", name) and not name.startswith("refs/tags/"):
            found.append(name)
    for word in ("hotfix", "release"):
        if re.search(rf"{word}\\?[/-]", text) and not any(n.startswith(word) for n in found):
            found.append(f"{word}/x")
    return list(dict.fromkeys([*found[:7], "feature/x"]))


def literals(nodes: list[expr.Node], names: tuple[str, ...]) -> list[str]:
    """Text that conditions compare a branch with."""
    found = []
    for node in nodes:
        for part in expr.walk(node):
            if part.kind in ("op", "call") and len(part.args) >= 2:
                sides = part.args
                if any(s.kind == "name" and s.value in names for s in sides):
                    found += [str(s.value) for s in sides if s.kind == "text" and isinstance(s.value, str)]
    return found
