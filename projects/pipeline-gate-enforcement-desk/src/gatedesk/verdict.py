"""The drill: on every way into production, make one gate fail and see whether production changes."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from . import yamlpos
from .azure import Azure
from .errors import ReadError
from .github import GitHub
from .gitlab import GitLab
from .graph import Graph, Known, Pipeline, Unread
from .jenkins import Jenkins
from .model import GATES, Atom, Clock, Control, Loss, Route, Run, Unit

SYSTEMS = {c.system: c for c in (GitHub, Azure, Jenkins, GitLab)}
ORDER = ("leaks", "skipped", "unknown", "holds")  # the worst route decides
FINDING = {
    "tests": "A test fails",
    "code": "The code scan finds a flaw",
    "vulnerability": "The scan finds a critical flaw",
    "approval": "Nobody approves",
}
MOST_CONTROLS = 12  # of one gate in one file


@dataclass
class Hop:
    layer: str
    state: str  # red: passes it on, lost: here it disappears, blind: sees green, stop: release stopped, live: deployed, open
    title: str
    text: str
    line: int | None = None


@dataclass
class RouteVerdict:
    route: Route
    status: str
    control: Control | None = None
    loss: Loss | None = None
    hops: list[Hop] = field(default_factory=list)
    doubts: list[tuple[int, str]] = field(default_factory=list)


@dataclass
class Cell:
    gate: str
    status: str
    routes: list[RouteVerdict]
    controls: list[Control]
    notes: list[tuple[int, str]] = field(default_factory=list)

    @property
    def worst(self) -> RouteVerdict | None:
        return next((r for r in self.routes if r.status == self.status), None)


def guess(text: str) -> tuple[str, yamlpos.Map | None]:
    """Which system a file is for, from its own keys, and the YAML in it."""
    if re.search(r"^\s*(?:pipeline|node)\b[^\n:]*\{", text, re.M):
        return "jenkins", None
    doc = yamlpos.load(text)
    return _system(doc), doc


def _system(doc: yamlpos.Map) -> str:
    if "jobs" in doc and "on" in doc:
        return "github"
    if any(isinstance(s, dict) for s in yamlpos.listed(doc.get("stages"))) or {"steps", "trigger", "pool", "extends"} & set(doc):
        return "azure"
    if any(isinstance(j, dict) and {"script", "trigger"} & set(j) for j in doc.values()) or "include" in doc:
        return "gitlab"
    if isinstance(doc.get("jobs"), dict):
        return "github"
    if isinstance(doc.get("jobs"), list):
        return "azure"
    raise ReadError("This looks like none of the four: a GitHub workflow, an Azure pipeline, a Jenkinsfile or a GitLab file.")


def read(text: str, protected=(), commands=None, production=()) -> Pipeline:
    known = Known(tuple(protected), tuple((g, tuple(c)) for g, c in (commands or {}).items()), tuple(production))
    if not text.strip():
        raise ReadError("The file is empty.")
    try:
        system, doc = guess(text)
        return SYSTEMS[system](text, known, doc)
    except RecursionError:
        raise ReadError("The file is nested too deeply, or something in it refers to itself.") from None
    except (AttributeError, TypeError, ValueError, KeyError, IndexError) as error:
        raise ReadError("A part of the file has a shape the tool does not know, such as a list where a name belongs.") from error


def judge(pipeline: Pipeline, clock: Clock | None = None, gates: tuple[str, ...] = tuple(GATES)) -> dict[str, Cell]:
    try:
        return _judge(pipeline, clock or Clock(), gates)
    except RecursionError:
        raise ReadError("The file is nested too deeply.") from None
    except (AttributeError, TypeError, ValueError, KeyError, IndexError) as error:
        raise ReadError("A part of the file has a shape the tool does not know, such as a list where a name belongs.") from error


def _judge(pipeline: Pipeline, clock: Clock, gates: tuple[str, ...]) -> dict[str, Cell]:
    live: list[tuple[Route, Graph, Run, bool | None]] = []
    unread: dict[Unread, None] = {}
    seen: dict[tuple, Control] = {}
    deploys = assumed = False
    for route in pipeline.routes():
        graph = pipeline.graph(route)
        unread.update(dict.fromkeys(graph.unread))
        for control in graph.controls:
            seen.setdefault((control.gate, control.atom, control.unit), control)
        deploys |= bool(graph.production)
        assumed |= graph.assumed
        base = graph.run(route, None, clock)
        reach = graph.reached(base)[0]
        if reach is not False:
            live.append((route, graph, base, reach))
    cells = {}
    for gate in gates:
        controls = [c for c in seen.values() if c.gate == gate]
        notes = [(u.line, u.text) for u in unread if gate != "approval" or u.could_approve]
        routes = [_route(gate, *one, clock, controls[0]) for one in live] if controls else []
        if not live:
            missing = "No way of starting this pipeline reaches production." if deploys else (
                "The tool finds no production deployment in this file. Name the job under `production` in estate.yaml.")  # fmt: skip
            status, notes = "unknown", [(1, missing), *notes]
        elif controls:
            status = next(s for s in ORDER if any(r.status == s for r in routes))
        else:
            status = "unknown" if notes else "missing"
        if assumed:
            notes = [*notes, (1, "No deployment names its environment, so each one is taken for production.")]
        cells[gate] = Cell(gate, status, routes, controls, notes)
    return cells


def _route(gate: str, route: Route, graph: Graph, base: Run, reach: bool | None, clock: Clock, usual: Control) -> RouteVerdict:
    """One gate that holds is enough on a route, so the best control counts."""
    best = None
    for control in [c for c in graph.controls if c.gate == gate][:MOST_CONTROLS]:
        found = _drill(route, graph, base, control, clock)
        if best is None or ORDER.index(found.status) > ORDER.index(best.status):
            best = found
        if best.status == "holds":
            break
    if best:
        return best
    hop = Hop("job", "lost", "The gate is not asked", f"Started this way, the pipeline has no `{usual.tool}` step at all, and "
              "production is still deployed.", usual.line)  # fmt: skip
    return RouteVerdict(route, "skipped", None, None, [hop, _live(None)])


def _drill(route: Route, graph: Graph, base: Run, control: Control, clock: Clock) -> RouteVerdict:
    runs = graph.ran(base, control)
    if runs is False:
        unit = graph.units[graph.unit_of(control)]
        hop = Hop("job", "lost", "The gate is not asked", f"On this way in, `{control.tool}` never runs, and production is "
                  "still deployed.", unit.cond_line or control.line)  # fmt: skip
        return RouteVerdict(route, "skipped", control, None, [hop, _live(None)])
    drill = graph.run(route, control, clock)
    reach, atom, unit = graph.reached(drill)
    if reach is True and runs:
        loss = graph.explain(drill, atom, unit)
        return RouteVerdict(route, "leaks", control, loss, _hops(graph, control, loss, atom, unit), drill.doubts)
    if reach is False and runs:
        return RouteVerdict(route, "holds", control, None, _hops(graph, control, None, None, None))
    doubts = drill.doubts or base.doubts or [(control.line, "The file does not say what happens here.")]
    hop = Hop("job", "open", "The file does not say", doubts[0][1], doubts[0][0])
    return RouteVerdict(route, "unknown", control, None, [_finding(control), hop], doubts)


def _finding(control: Control) -> Hop:
    return Hop("finding", "red", FINDING[control.gate], "", control.line)


def _live(atom: Atom | None) -> Hop:
    return Hop("production", "live", "Production is deployed", atom.text[:80] if atom else "", atom.line if atom else None)


def _hops(graph: Graph, control: Control, loss: Loss | None, atom: Atom | None, target: Unit | None) -> list[Hop]:
    unit = graph.units[graph.unit_of(control)]
    step = next((s for s in unit.steps if any(a.id == control.atom for a in s.atoms)), None)
    name = unit.label or unit.id
    word = "Stage" if graph.system == "jenkins" else "Job"
    approval = control.gate == "approval"
    hops = [
        _finding(control),
        Hop("tool", "red", f"{control.tool} waits" if approval else f"{control.tool} reports a failure",
            "The run stands still until someone answers." if approval else "", control.line),
    ]  # fmt: skip
    if step is not None and step.script is not None and step.mode is not None:
        hops.append(Hop("shell", "red", "The script ends red", f"{step.mode.says}. The failure comes through.", step.script_line))
    hops.append(Hop("job", "red", f"{word} {name} {'waits' if approval else 'is red'}", "", unit.line))
    hops.append(Hop("graph", "red", "The deployment waits for it", "What comes after it does not start."))
    if loss is None:
        return [*hops, Hop("production", "stop", "Production is not touched", "")]
    lost = False
    for hop in hops:
        if hop.layer == loss.layer:
            hop.state, hop.text, hop.line, lost = "lost", loss.text, loss.line, True
            hop.title = {"tool": f"{control.tool} lets it pass", "shell": "The script ends green",
                         "job": f"{word} {name} does not count as red",
                         "graph": "The deployment starts anyway"}[hop.layer]  # fmt: skip
        elif lost:
            hop.state, hop.text = "blind", ""
            hop.title = {"shell": "The script ends green", "job": f"{word} {name} is green",
                         "graph": "The deployment sees only green"}[hop.layer]  # fmt: skip
    return [*hops, _live(atom)]


