"""Writes the change that closes a leak, and offers it only when the drill on the changed file proves it."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

import yaml

from . import groovy
from .errors import ReadError
from .graph import Pipeline
from .model import GATES, Clock, Control, Loss, Step
from .verdict import Cell, RouteVerdict, judge, read

MOST_EDITS = 6


@dataclass
class Proposal:
    kind: str  # edit: the text is ready, setting: outside the file, by_hand, missing, none: the gate holds
    text: str | None = None
    edits: list[str] = field(default_factory=list)
    reason: str = ""
    environment: str | None = None


def propose(text: str, gate: str, known: dict, clock: Clock | None = None) -> Proposal:
    first = inspect(text, known, clock, (gate,))[1][gate]
    if first.status == "holds":
        return Proposal("none", reason="This gate already holds.")
    if first.status == "missing":
        return Proposal("missing", reason="The file has no such gate. Somebody has to add it before the deployment.")
    if first.status == "unknown":
        return Proposal("by_hand", reason="The tool writes no change for what it cannot see. Answer it in the file or in estate.yaml, then "
                        "drill again.")  # fmt: skip
    current, edits = text, []
    for _ in range(MOST_EDITS):
        try:
            pipeline, cells = inspect(current, known, clock, (gate,))
        except ReadError:
            break
        cell = cells[gate]
        if cell.status == "holds":
            return _checked(text, current, edits, known, clock)
        worst = cell.worst
        if worst and worst.loss and worst.loss.kind == "setting" and not (worst.control and worst.control.fix):
            place = worst.control.tool.removeprefix("environment ")
            return Proposal("setting", environment=place, reason=f"This is not in the file. Give the environment `{place}` a "
                            "required approver in the settings of the CI system, then record it in estate.yaml.")  # fmt: skip
        change = _change(pipeline, cell, worst, current)
        if change is None:
            break
        current, said = change
        edits.append(said)
    return Proposal("by_hand", reason="The tool has no safe change for this one. Edit the file, and the drill runs again.")


def _read(text: str, known: dict, clock: Clock | None) -> Pipeline:
    if clock is None:
        return read(text, **known)
    key = (text, repr(known))
    if key not in clock.pipelines:
        clock.pipelines[key] = read(text, **known)
    return clock.pipelines[key]


def inspect(text: str, known: dict, clock: Clock | None, gates: tuple[str, ...] = tuple(GATES)) -> tuple[Pipeline, dict[str, Cell]]:
    pipeline = _read(text, known, clock)
    return pipeline, judge(pipeline, clock, gates)


def _checked(before: str, after: str, edits: list[str], known: dict, clock: Clock | None) -> Proposal:
    """No gate that held may be worse off, and every way into production must still be one."""
    old, new = (judge(_read(t, known, clock), clock) for t in (before, after))
    lost = [g for g in old if old[g].status == "holds" and new[g].status != "holds"]
    ways = [{r.route.label for c in cells.values() for r in c.routes} for cells in (old, new)]
    if lost or ways[0] - ways[1]:
        return Proposal("by_hand", reason="The change the tool would make here would weaken another gate or close a way in.")
    return Proposal("edit", after, edits)


def _change(pipeline: Pipeline, cell: Cell, worst: RouteVerdict | None, text: str) -> tuple[str, str] | None:
    if worst is None:
        return None
    lines = text.split("\n")
    control = worst.control or (cell.controls[0] if cell.controls else None)
    if control is None:
        return None
    if worst.status == "skipped":
        said = _always_ask(pipeline, control, lines)
    elif worst.loss is None:
        return None
    else:
        graph = pipeline.graph(worst.route)
        unit = graph.units[graph.unit_of(control)]
        step = next((s for s in unit.steps if any(a.id == control.atom for a in s.atoms)), None)
        said = _close(pipeline, graph, worst.loss, control, step, unit, lines)
    new = "\n".join(lines)
    return (new, said) if said and new != text else None


def _close(pipeline, graph, loss: Loss, control: Control, step: Step | None, unit, lines: list[str]) -> str | None:
    kind, system, at = loss.kind, pipeline.system, loss.line - 1
    if kind in ("tool", "setting") and control.fix:
        return _tool(control, lines)
    if kind == "or":
        for i in range(at, min(at + 8, len(lines))):
            new = re.sub(r"\s*\|\|\s*(?:true|:|exit 0)(?=\s*(?:$|['\"#;)\]]))", "", lines[i], count=1)
            if new != lines[i]:
                lines[i] = new
                return f"Line {i + 1}: take away what turns the failure into a success"
        return None
    if kind in ("pipe", "next") and step is not None and step.script is not None:
        if "set +e" in step.script.text:
            return None
        option = "set -o pipefail" if kind == "pipe" and step.mode.errexit else "set -eo pipefail"
        done = _first_line(system, step, lines, option)
        if not done and system == "github" and kind == "pipe" and (key := re.match(r"(\s*(?:- )?)run\s*:", lines[step.script_line - 1])):
            lines[step.script_line - 1 : step.script_line] = [
                f"{key.group(1)}shell: bash", " " * len(key.group(1)) + lines[step.script_line - 1][len(key.group(1)) :]]  # fmt: skip
            return f"Line {step.script_line}: `shell: bash` turns on pipefail"
        return f"Line {step.script_line}: start the script with `{option}`" if done else None
    if kind in ("job_continue", "step_continue"):
        if re.match(r"\s*(?:continue-on-error|continueOnError|allow_failure)\s*:", lines[at]):
            taken = lines.pop(at).split("#")[0].strip()
            return f"Line {at + 1}: remove `{taken}`"
        return None
    if kind == "manual_optional":
        found = re.match(r"(\s*(?:- )?)when\s*:\s*manual", lines[at])
        if not found:
            return None
        lines.insert(at + 1, f"{' ' * len(found.group(1))}allow_failure: false")
        return f"Line {at + 1}: make GitLab wait for the manual job"
    if kind == "catch" and system == "jenkins":
        return _unwrap(loss.line, lines)
    if kind == "condition":
        return _condition(system, lines, at)
    if kind == "not_waited":
        return _wait(pipeline, graph, loss, unit, lines)
    return None


def _tool(control: Control, lines: list[str]) -> str | None:
    at = control.line - 1
    if control.fix[0] == "replace":
        _, pattern, new = control.fix
        for i in range(at, min(at + 8, len(lines))):
            changed = re.sub(pattern, new, lines[i], count=1)
            if changed != lines[i]:
                lines[i] = changed
                return f"Line {i + 1}: make `{control.tool}` fail when it finds something"
        return None
    _, key, value = control.fix
    found = re.match(r"(\s*(?:- )?)(uses|task)\s*:", lines[at])
    if not found:
        return None
    column, section = len(found.group(1)), "with" if found.group(2) == "uses" else "inputs"
    end = at + 1
    while end < len(lines) and (not lines[end].strip() or _indent(lines[end]) >= column):
        end += 1
    said = f"set `{key}: {value}`"
    for i in range(at + 1, end):
        if re.match(rf"\s*{re.escape(key)}\s*:", lines[i]):
            lines[i] = f"{' ' * _indent(lines[i])}{key}: {value}"
            return f"Line {i + 1}: {said}"
    for i in range(at + 1, end):
        if re.fullmatch(rf"\s{{{column}}}{section}\s*:\s*(?:#.*)?", lines[i]):
            inner = _indent(lines[i + 1]) if i + 1 < end else column + 2
            lines.insert(i + 1, f"{' ' * inner}{key}: {value}")
            return f"Line {i + 2}: {said}"
        if re.match(rf"\s{{{column}}}{section}\s*:", lines[i]):
            return None
    lines[at + 1 : at + 1] = [f"{' ' * column}{section}:", f"{' ' * (column + 2)}{key}: {value}"]
    return f"Line {at + 2}: {said}"


def _first_line(system: str, step: Step, lines: list[str], option: str) -> bool:
    at = step.script_line - 1
    if system == "jenkins":
        return _first_line_jenkins(lines, at, option)
    found = re.match(r"(\s*(?:- )?)([\w-]+)\s*:\s*(.*)$", lines[at])
    if not found:
        return False
    column, key, rest = len(found.group(1)), found.group(2), found.group(3).strip()
    if re.fullmatch(r"\|[+-]?\s*(?:#.*)?", rest):
        inner = next((_indent(x) for x in lines[at + 1 :] if x.strip()), column + 2)
        lines.insert(at + 1, f"{' ' * inner}{option}")
        return True
    if not rest or rest[0] in "|>&*!{[" or (at + 1 < len(lines) and lines[at + 1].strip() and _indent(lines[at + 1]) > column):
        return False
    try:
        command = yaml.safe_load(rest)
    except yaml.YAMLError:
        return False
    if not isinstance(command, str) or "\n" in command:
        return False
    pad = " " * (column + 2)
    lines[at : at + 1] = [f"{found.group(1)}{key}: |", f"{pad}{option}", f"{pad}{command}"]
    return True


def _first_line_jenkins(lines: list[str], at: int, option: str) -> bool:
    found = re.match(r"(\s*)(.*?)('''|\"\"\")(.*)$", lines[at])
    if found:
        lead, before, quote, rest = found.groups()
        pad = lead + "  "
        if rest.startswith("#!"):
            lines.insert(at + 1, f"{pad}{option}")
        elif rest.strip():
            return False
        else:
            pad = " " * _indent(lines[at + 1]) if at + 1 < len(lines) and lines[at + 1].strip() else pad
            lines[at : at + 1] = [f"{lead}{before}{quote}#!/bin/bash", f"{pad}{option.replace('set -o', 'set -eo')}"]
        return True
    found = re.match(r"(\s*)(.*?\bsh\s*\(?\s*(?:script:\s*)?)(['\"])((?:[^'\"\\]|\\.)*)\3(.*)$", lines[at])
    if not found:
        return False
    lead, before, quote, command, after = found.groups()
    pad = lead + "  "
    # /bin/sh may not know pipefail, so the script names bash, and then has to ask for -e itself.
    lines[at : at + 1] = [f"{lead}{before}{quote * 3}#!/bin/bash", f"{pad}set -eo pipefail", f"{pad}{command}",
                          f"{lead}{quote * 3}{after}"]  # fmt: skip
    return True


def _unwrap(line: int, lines: list[str]) -> str | None:
    """Take `catchError { }` away and keep what is inside."""

    def search(statements):
        for one in statements:
            if one.line == line and one.name in ("catchError", "warnError") and one.bodies:
                return one
            for body in one.bodies:
                if found := search(body.statements):
                    return found
        return None

    found = search(groovy.parse("\n".join(lines)))
    if not found:
        return None
    start, end = line - 1, found.bodies[0].end - 1
    if not lines[start].rstrip().endswith("{") or lines[end].strip() != "}":
        return None
    shift = min((_indent(x) for x in lines[start + 1 : end] if x.strip()), default=0) - _indent(lines[start])
    lines[start : end + 1] = [x[shift:] if x.strip() else x for x in lines[start + 1 : end]]
    return f"Line {line}: remove `{found.name}`, so that the failure ends the build"


def _condition(system: str, lines: list[str], at: int) -> str | None:
    line = lines[at]
    if system == "azure":
        found = re.match(r"(\s*(?:- )?condition\s*:\s*)([^\s'\"|>].*?)(\s+#.*)?$", line)
        if not found:
            return None
        lead, source, note = found.groups()
        new = re.sub(r"\b(?:succeededOrFailed|always)\(\)", "succeeded()", source)
        if new == source:
            new = f"and(succeeded(), {source})"
        lines[at] = f"{lead}{new}{note or ''}"
        return f"Line {at + 1}: ask for succeeded() as well"
    if system == "github":
        new = re.sub(r"\balways\(\)|!\s*cancelled\(\)", "success()", line)
        said = "ask for success() again"
    elif system == "gitlab":
        new = re.sub(r"(when\s*:\s*)always", r"\1on_success", line)
        said = "start only when everything before it succeeded"
    else:
        return None
    lines[at] = new
    return f"Line {at + 1}: {said}" if new != line else None


def _wait(pipeline: Pipeline, graph, loss: Loss, unit, lines: list[str]) -> str | None:
    target, system = graph.units[loss.unit], pipeline.system
    if system == "azure":
        if target.stage == unit.stage:
            name, key, start = unit.extra["job"], "dependsOn", target.line
        else:
            stage = next(s for s in graph.stages if s["name"] == target.stage)
            name, key, start = unit.stage, "dependsOn", stage["line"]
    else:
        name, key, start = unit.id, "needs", target.line
    if system == "jenkins" or not re.fullmatch(r"[\w.-]+", name):
        return None
    column = _indent(lines[start - 1]) if system != "azure" else len(re.match(r"\s*(?:- )?", lines[start - 1]).group())
    said = f"make `{loss.unit}` wait for `{name}`"
    for i in range(start - (system == "azure"), len(lines)):
        line = lines[i]
        if i >= start and line.strip() and _indent(line) < column + (system != "azure"):
            break
        found = re.match(rf"(\s*(?:- )?{key}\s*:\s*)(.*?)(\s+#.*)?$", line)
        if not found or (system == "azure" and len(re.match(r"\s*(?:- )?", line).group()) != column):
            continue
        lead, value, note = found.groups()
        if value.startswith("[") and value.endswith("]"):
            inner = value[1:-1].strip()
            lines[i] = f"{lead}[{inner + ', ' if inner else ''}{name}]{note or ''}"
        elif not value:
            pad = re.match(r"\s*", lines[i + 1]).group() if i + 1 < len(lines) else ""
            lines.insert(i + 1, f"{pad}- {name}")
        elif re.fullmatch(r"['\"]?[\w.-]+['\"]?", value):
            lines[i] = f"{lead}[{value}, {name}]{note or ''}"
        else:
            return None
        return f"Line {i + 1}: {said}"
    if system == "gitlab" or start >= len(lines):
        return None  # without `needs` the job waits for its stage, and adding `needs` would end that
    pad = " " * (column if system == "azure" else _indent(lines[start]))
    lines.insert(start, f"{pad}{key}: [{name}]")
    return f"Line {start + 1}: {said}"


def _always_ask(pipeline: Pipeline, control: Control, lines: list[str]) -> str | None:
    """Remove the condition that lets a run go past the gate."""
    at = control.line - 1
    if pipeline.system == "jenkins":
        path = (control.unit or control.atom.rsplit("/", 2)[0]).split(" / ")
        units = pipeline.whole.units
        for size in range(len(path), 0, -1):
            unit = units.get(" / ".join(path[:size]))
            if unit and unit.extra.get("when"):
                start, end = (n - 1 for n in unit.extra["when"])
                if not lines[start].strip().startswith("when") or not lines[end].rstrip().endswith("}"):
                    return None
                if start != end and lines[end].strip() != "}":
                    return None
                del lines[start : end + 1]
                return f"Lines {start + 1} to {end + 1}: remove the `when` block, so that the gate always runs"
        return None
    for i in range(at, -1, -1):
        rule = re.match(r"(\s*)- \$\{\{\s*if\b.*\}\}\s*:\s*$", lines[i])
        if rule and i < at and _indent(lines[i]) < _indent(lines[at]):
            end = i + 1
            while end < len(lines) and (not lines[end].strip() or _indent(lines[end]) > len(rule.group(1))):
                end += 1
            if end < len(lines) and re.match(r"\s*- \$\{\{\s*else", lines[end]):
                return None
            shift = _indent(lines[i + 1]) - len(rule.group(1))
            taken = lines[i].strip().removeprefix("- ")
            lines[i:end] = [x[shift:] if x.strip() else x for x in lines[i + 1 : end]]
            return f"Line {i + 1}: remove `{taken}`, so that the gate always runs"
    graphs = [pipeline.graph(r) for r in pipeline.routes()]
    owner = control.unit or control.atom.rsplit("/", 2)[0]
    unit = next((g.units[owner] for g in graphs if owner in g.units), None)
    spots = [unit.cond_line] if unit and unit.cond is not None else []
    spots += [s.cond_line for s in unit.steps if s.cond is not None and any(a.id == control.atom for a in s.atoms)] if unit else []
    for spot in spots:
        if re.match(r"\s*(?:if|condition)\s*:\s*[^|>]", lines[spot - 1]):
            taken = lines.pop(spot - 1).strip()
            return f"Line {spot}: remove `{taken}`, so that the gate always runs"
    return None


def _indent(line: str) -> int:
    return len(line) - len(line.lstrip(" "))
