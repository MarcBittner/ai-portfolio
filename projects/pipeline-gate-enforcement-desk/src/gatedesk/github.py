"""GitHub Actions: jobs with `needs`, a built-in success() in most conditions, and `bash -e` for scripts."""

from __future__ import annotations

import re

from . import expr, yamlpos
from .errors import ReadError
from .expr import UNKNOWN
from .graph import Graph, Pipeline, Unread, block, branches, literals, script_of
from .model import Atom, Control, Loss, Route, Run, Step, Unit, both
from .shell import Mode

PLAIN = Mode(True, False, "GitHub runs this script with `bash -e`, without pipefail")
BASH = Mode(True, True, "`shell: bash` runs this script with -e and pipefail")
STATUS = ("always", "success", "failure", "cancelled")
SPLIT = re.compile(r"\$\{\{(.*?)\}\}", re.S)


def condition(value, line: int):
    """An `if`, which may stand in ${{ }} or not."""
    if value is None:
        return None
    if isinstance(value, bool):
        return expr.Node("text", value)
    text = str(value).strip()
    whole = re.fullmatch(r"\$\{\{(.*)\}\}", text, re.S)
    if whole and "${{" not in whole.group(1):
        text = whole.group(1)
    elif "${{" in text:
        text = SPLIT.sub(r"(\1)", text)
    return expr.parse(text, line)


class Scope(expr.Scope):
    def __init__(self, route: Route, graph: GitHubGraph | None, run: Run | None, inputs: dict):
        self.route, self.graph, self.run, self.inputs = route, graph, run, inputs
        self.unit: Unit | None = None
        self.failed: bool | None = None  # None outside a job's steps
        self.in_steps = False

    def equal(self, a, b):
        if UNKNOWN not in (a, b) and isinstance(a, bool) != isinstance(b, bool):
            # GitHub turns both sides into numbers, and a word is not a number.
            other = b if isinstance(a, bool) else a
            flag = a if isinstance(a, bool) else b
            return str(other) == str(int(flag)) if other not in (None, "") else not flag
        return super().equal(a, b)

    def name(self, path: str):
        route = self.route
        event = {"push": "push", "tag": "push", "manual": "workflow_dispatch"}.get(route.event, route.event)
        known = {
            "github.ref": route.full_ref,
            "github.ref_name": route.ref,
            "github.ref_type": "tag" if route.event == "tag" else "branch",
            "github.event_name": event,
            "github.head_ref": None,
            "github.base_ref": None,
        }
        if path in known:
            return known[path]
        for prefix in ("inputs.", "github.event.inputs."):
            if path.startswith(prefix):
                if route.event != "manual":
                    return None
                value = self.inputs.get(path.removeprefix(prefix))
                return str(value).lower() if prefix != "inputs." and isinstance(value, bool) else value
        found = re.fullmatch(r"needs\.([\w*-]+)\.result", path)
        if found and self.run and found.group(1) in self.run.results:
            result = self.run.results[found.group(1)]
            return UNKNOWN if result == "unknown" else result
        return UNKNOWN

    def call(self, path: str, args: list):
        name = path.lower()
        if name == "always":
            return True
        if name == "cancelled":
            return False
        if name in ("success", "failure"):
            if self.in_steps:
                good = expr.negate(self.failed)
            else:
                good = settled([self.run.results[a] for a in self.graph.ancestors[self.unit.id]])
                if name == "failure":
                    results = [self.run.results[a] for a in self.graph.ancestors[self.unit.id]]
                    return True if "failure" in results else UNKNOWN if "unknown" in results else False
            return expr.of(good if name == "success" else expr.negate(good))
        if name in expr.TEXT_CALLS:
            return expr.text_call(name, args)
        return UNKNOWN

    def starts(self, cond, line: int, run: Run) -> bool | None:
        if cond is None:
            return self.call("success", []) if self.call("success", []) is not UNKNOWN else None
        value = self.test(cond)
        if not any(n.kind == "call" and n.value.lower() in STATUS for n in expr.walk(cond)):
            value = both(value, expr.truth(self.call("success", [])))
        if value is None:
            run.doubt(line, "The condition asks for something that is only known during a run.")
        return value

    def flag(self, value) -> bool | None:
        return value if isinstance(value, bool) else self.test(condition(value, 1))


def settled(results: list[str]) -> bool | None:
    if any(r in ("failure", "skipped") for r in results):
        return False
    return None if "unknown" in results else True


class GitHubGraph(Graph):
    inputs: dict

    def run(self, route, probe, clock=None):
        run = Run(probe, clock)
        scope = Scope(route, self, run, {**self.inputs, **route.switch})
        for unit in self.units.values():
            scope.unit, scope.in_steps = unit, False
            starts = scope.starts(unit.cond, unit.cond_line, run)
            if starts is False:
                run.results[unit.id] = "skipped"
                continue
            if run.fired and any(run.results[a] == "failure" for a in self.ancestors[unit.id]):
                run.ignored[unit.id] = Loss("condition", "graph", unit.cond_line, f"`{unit.id}` waits, but its `if` also "
                                            "holds after a failure. It replaces the built-in success().", unit.id)  # fmt: skip
            run.units[unit.id] = starts
            if block(unit, run):
                run.results[unit.id] = "failure"
                continue
            run.certain, scope.in_steps = starts, True
            failed = self.run_steps(unit, run, scope)
            run.certain, scope.in_steps = True, False
            if starts is None and failed is not False:
                failed = None
            if failed is not False and unit.tolerate is not None:
                tolerated = scope.flag(unit.tolerate)
                if tolerated:
                    if run.fired:
                        run.lose("job_continue", "job", unit.tolerate_line,
                                 f"Job `{unit.id}` may fail. For the jobs after it, it counts as a success.")  # fmt: skip
                    failed = False
                elif tolerated is None:
                    run.doubt(unit.tolerate_line, "continue-on-error depends on the run.")
                    failed = None
            run.results[unit.id] = {True: "failure", False: "success", None: "unknown"}[failed]
            if starts is None:
                run.results[unit.id] = "unknown"
        return run


class GitHub(Pipeline):
    system, label = "github", "GitHub Actions"

    def __init__(self, text, known, doc=None):
        super().__init__(text, known)
        self.doc = doc if doc is not None else yamlpos.load(text)
        jobs = self.doc.get("jobs")
        if not isinstance(jobs, yamlpos.Map) or not all(isinstance(j, yamlpos.Map) for j in jobs.values()):
            raise ReadError("`jobs` must be a set of named jobs.", self.doc.at("jobs"))
        on = self.doc.get("on")
        self.on = on if isinstance(on, dict) else {str(e): None for e in yamlpos.listed(on)}
        dispatch = self.on.get("workflow_dispatch")
        inputs = dispatch.get("inputs") if isinstance(dispatch, dict) else None
        self.inputs = {k: v if isinstance(v, dict) else {} for k, v in inputs.items()} if isinstance(inputs, dict) else {}
        self.defaults = {}
        for name, spec in self.inputs.items():
            plain = False if spec.get("type") == "boolean" else ""
            value = spec.get("default", plain)
            self.defaults[name] = value if isinstance(value, bool) else str(value)
        self.conditions = [condition(j.get("if"), j.at("if")) for j in jobs.values() if "if" in j]
        self.per_route = bool(re.search(r"environment:.*\$\{\{|name:\s*\$\{\{", text))

    def key(self, route):
        return route if self.per_route else None

    def routes(self):
        found = []
        push = self.on.get("push") if "push" in self.on else False
        rules = push if isinstance(push, dict) else {}
        wanted = [str(b) for b in yamlpos.listed(rules.get("branches"))]
        names = branches(self.text, wanted + literals(self.conditions, ("github.ref", "github.ref_name")))
        if push is not False:
            only_tags = ("tags" in rules or "tags-ignore" in rules) and not ("branches" in rules or "branches-ignore" in rules)
            avoid = [str(b) for b in yamlpos.listed(rules.get("branches-ignore"))]
            for name in names:
                if not only_tags and _allowed(name, wanted) and not any(expr.glob(name, a, False) for a in avoid):
                    found.append(Route(f"push to {name}", "push", name))
            tags = [str(t) for t in yamlpos.listed(rules.get("tags"))]
            tag = re.sub(r"\*+|\[.*?\]\+?", "1", tags[0]) if tags else "v1.0.0"
            if tags or not ("branches" in rules or "branches-ignore" in rules):
                found.append(Route(f"tag {tag}", "tag", tag))
        if "release" in self.on:
            found.append(Route("release published", "release", "v1.0.0"))
        if "schedule" in self.on:
            found.append(Route("on schedule", "schedule", names[0]))
        if "workflow_dispatch" in self.on:
            found.append(Route("manual run", "manual", names[0]))
            for name, spec in self.inputs.items():
                default = self.defaults[name]
                if isinstance(default, bool):
                    others = [not default]
                else:
                    others = [str(o) for o in yamlpos.listed(spec.get("options")) if str(o) != default][:4]
                for value in others:
                    shown = str(value).lower() if isinstance(value, bool) else value
                    found.append(Route(f"manual run, {name} = {shown}", "manual", names[0], ((name, value),)))
            found.append(Route("manual run from feature/x", "manual", "feature/x"))
        for name in ("workflow_run", "workflow_call", "repository_dispatch"):
            if name in self.on:
                found.append(Route(f"started by {name}", name, names[0]))
        return found

    def build(self, route):
        unread = []
        if {"workflow_run", "workflow_call"} & set(self.on):
            unread.append(Unread(self.doc.at("on"), "Another workflow starts this one. Its gates are in that file."))
        scope = Scope(route, None, None, {**self.defaults, **route.switch})
        units = [self.job(name, job, scope, unread) for name, job in self.doc["jobs"].items()]
        graph = GitHubGraph(units, "github", self.known, unread)
        graph.inputs = self.defaults
        for unit in units:
            place = unit.environment
            if place and any(u is unit for _, u in graph.production.values()):
                held = place in self.known.protected
                graph.controls.append(Control(
                    "approval", unit.environment_line, f"environment {place}", held,
                    "" if held else f"The file names the environment `{place}`. In estate.yaml it has no required "
                    "reviewers, so GitHub starts the job at once.", unit=unit.id))  # fmt: skip
        return graph

    def job(self, name: str, job: yamlpos.Map, scope: Scope, unread: list) -> Unit:
        place = job.get("environment")
        place_line = job.at("environment")
        if isinstance(place, dict):
            place_line, place = place.at("name"), place.get("name")
        if isinstance(place, str) and "${{" in place:
            place = SPLIT.sub(lambda m: _shown(scope.value(expr.parse(m.group(1), place_line))), place)
        unit = Unit(name, job.line - 1 if job.line > self.doc["jobs"].at(name) else job.line, str(job.get("name") or name),
                    [str(n) for n in yamlpos.listed(job.get("needs"))], cond=condition(job.get("if"), job.at("if")),
                    cond_line=job.at("if"), tolerate=job.get("continue-on-error"), tolerate_line=job.at("continue-on-error"),
                    environment=str(place) if place else None, environment_line=place_line)  # fmt: skip
        unit.line = self.doc["jobs"].at(name)
        unit.extra = {"needs_line": job.at("needs") if "needs" in job else 0}
        if job.get("uses"):
            unread.append(Unread(job.at("uses"), f"Job `{name}` runs another workflow file, `{job['uses']}`.", True))
            unit.steps.append(Step(job.at("uses"), name, call=Atom(job.at("uses"), str(job["uses"]), call=str(job["uses"]))))
            return unit
        steps = job.get("steps") or []
        if not isinstance(steps, list) or not all(isinstance(s, yamlpos.Map) for s in steps):
            raise ReadError(f"The steps of job `{name}` must be a list.", job.at("steps"))
        shell = self.default_shell(self.doc) or None
        shell = self.default_shell(job) or shell
        windows = "windows" in str(job.get("runs-on", ""))
        for step in steps:
            unit.steps.append(self.step(step, shell or ("pwsh" if windows else None), unread))
        return unit

    @staticmethod
    def default_shell(where: dict) -> str | None:
        run = (where.get("defaults") or {}).get("run") if isinstance(where.get("defaults"), dict) else None
        return str(run["shell"]) if isinstance(run, dict) and run.get("shell") else None

    @staticmethod
    def step(step: yamlpos.Map, shell: str | None, unread: list) -> Step:
        name = str(step.get("name") or step.get("uses") or step.get("run") or "step").strip().split("\n")[0]
        found = Step(step.line, name, cond=condition(step.get("if"), step.at("if")), cond_line=step.at("if"),
                     tolerate=step.get("continue-on-error"), tolerate_line=step.at("continue-on-error"),
                     id=step.get("id"))  # fmt: skip
        if step.get("run") is not None:
            shell = str(step.get("shell") or shell or "")
            found.script = script_of(step["run"], step.at("run"), shell.startswith(("pwsh", "powershell")))
            found.script_line = step.at("run")
            if not shell:
                found.mode = PLAIN
            elif shell == "bash":
                found.mode = BASH
            elif shell == "sh":
                found.mode = Mode(True, False, "`shell: sh` runs this script with -e, without pipefail")
            else:
                found.mode = Mode(bool(re.search(r"\s-\w*e", shell)), "pipefail" in shell, f"The step sets `shell: {shell}`")
        elif step.get("uses"):
            uses = str(step["uses"])
            inputs = step.get("with") if isinstance(step.get("with"), dict) else {}
            found.call = Atom(step.at("uses"), uses, call=uses, inputs=inputs)
            if uses.startswith("./"):
                unread.append(Unread(step.at("uses"), f"The local action `{uses}` is another file."))
        return found


def _shown(value) -> str:
    return "?" if value is UNKNOWN else str(value or "")


def _allowed(name: str, patterns: list[str]) -> bool:
    """The last pattern that matches decides, and `!` turns it round."""
    if not patterns:
        return True
    allowed = False
    for pattern in patterns:
        if expr.glob(name, pattern.removeprefix("!"), False):
            allowed = not pattern.startswith("!")
    return allowed
