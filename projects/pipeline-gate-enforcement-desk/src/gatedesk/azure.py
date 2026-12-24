"""Azure DevOps YAML: stages in a row, conditions that replace succeeded(), and scripts without `set -e`."""

from __future__ import annotations

import re

from . import expr, yamlpos
from .errors import ReadError
from .expr import UNKNOWN
from .graph import Graph, Pipeline, Unread, block, branches, literals, script_of
from .model import Atom, Control, Loss, Route, Run, Step, Unit
from .shell import Mode

LOOSE = Mode(False, False, "Azure runs this script without `set -e` and without pipefail")
BRANCH_NAMES = ("variables.Build.SourceBranch", "variables.Build.SourceBranchName")
SPLIT = re.compile(r"\$\{\{(.*?)\}\}", re.S)
SHELL_TASKS = {"bash": "script", "cmdline": "script", "azurecli": "inlineScript", "shellscript": None,
               "powershell": "script", "azurepowershell": "Inline"}  # fmt: skip


class Scope(expr.Scope):
    def __init__(self, route: Route, values: dict, variables: dict):
        self.route, self.values, self.variables = route, values, variables
        self.failed: bool | None = False
        self.results: dict[str, str] = {}  # by the name the condition uses
        self.around: list[str] = []  # results of everything before this stage, job or step
        self.in_steps = False

    def name(self, path: str):
        route = self.route
        if path.startswith("parameters."):
            return self.values.get(path.removeprefix("parameters."), UNKNOWN)
        path = path.removeprefix("variables.")
        known = {
            "Build.SourceBranch": route.full_ref,
            "Build.SourceBranchName": route.ref.rsplit("/", 1)[-1],
            "Build.Reason": {"manual": "Manual", "schedule": "Schedule"}.get(route.event, "IndividualCI"),
        }
        if path in known:
            return known[path]
        found = re.fullmatch(r"(?:dependencies|stageDependencies)\.(.+)\.result", path)
        if found:
            result = self.results.get(found.group(1), "unknown")
            return UNKNOWN if result == "unknown" else result
        if path in route.switch:
            return route.switch[path]
        if path in self.variables:
            return self.variables[path]
        if re.fullmatch(r"\w+", path):
            return None if any(path == s for s in self.asked) else UNKNOWN
        return UNKNOWN

    asked: tuple[str, ...] = ()

    def call(self, path: str, args: list):
        name = path.lower()
        tri = [expr.truth(a) for a in args]
        if name in ("and", "or"):
            if name == "and":
                return False if False in tri else UNKNOWN if None in tri else True
            return True if True in tri else UNKNOWN if None in tri else False
        if name == "not" and args:
            return expr.of(expr.negate(tri[0]))
        if name in ("eq", "ne") and len(args) == 2:
            same = self.equal(*args)
            return expr.of(same if name == "eq" else expr.negate(same))
        if name in ("in", "notin") and args:
            same = [self.equal(args[0], a) for a in args[1:]]
            found = True if True in same else None if None in same else False
            return expr.of(found if name == "in" else expr.negate(found))
        if name in expr.TEXT_CALLS:
            return expr.text_call(name, args)
        if name == "always":
            return True
        if name in ("canceled", "cancelled"):
            return False
        if name in ("succeeded", "failed", "succeededorfailed"):
            if self.in_steps:
                failed = self.failed
                return expr.of({"succeeded": expr.negate(failed), "failed": failed, "succeededorfailed": True}[name])
            around = [self.results.get(str(a), "unknown") for a in args] if args else self.around
            if name == "succeededorfailed":
                return not (args and "Skipped" in around)
            if name == "failed":
                return True if "Failed" in around else UNKNOWN if "unknown" in around else False
            if any(r in ("Failed", "Skipped") for r in around):
                return False
            return UNKNOWN if "unknown" in around else True
        return UNKNOWN

    def starts(self, cond, line: int, run: Run) -> bool | None:
        if cond is None:
            return expr.truth(self.call("succeeded", []))
        value = self.test(cond)
        if value is None:
            run.doubt(line, "The condition asks for something that is only known during a run.")
        return value

    def flag(self, value) -> bool | None:
        if isinstance(value, bool):
            return value
        return {"true": True, "false": False}.get(str(value).lower())


class AzureGraph(Graph):
    """Units are jobs. `stages` holds what decides about each stage."""

    stages: list[dict]
    scope_parts: tuple

    def run(self, route, probe, clock=None):
        run = Run(probe, clock)
        scope = Scope(route, *self.scope_parts[:2])
        scope.asked = self.scope_parts[2]
        stage_results: dict[str, str] = {}
        for stage in self.stages:
            scope.in_steps = False
            scope.results = stage_results
            scope.around = [stage_results[s] for s in stage["before"]]
            starts = scope.starts(stage["cond"], stage["cond_line"], run)
            red_before = run.fired and "Failed" in scope.around
            if starts is not False and red_before:
                for unit in stage["units"]:
                    run.ignored[unit.id] = Loss("condition", "graph", stage["cond_line"], (
                        f"Stage `{stage['name']}` has a condition of its own. On Azure it replaces the built-in "
                        "succeeded(), so a red stage before it no longer counts."), stage["name"])  # fmt: skip
            results: dict[str, str] = {}
            for unit in stage["units"]:
                self.job(unit, stage, starts, results, scope, run)
            stage_results[stage["name"]] = _sum(list(results.values())) if starts is not False else "Skipped"
        return run

    def job(self, unit: Unit, stage: dict, stage_starts, results: dict, scope: Scope, run: Run) -> None:
        name = unit.extra["job"]
        if stage_starts is False:
            results[name] = "Skipped"
            return
        scope.in_steps = False
        scope.results = results
        ancestors = [n for n in unit.extra["before"] if n in results]
        scope.around = [results[a] for a in ancestors]
        starts = scope.starts(unit.cond, unit.cond_line, run)
        if starts is False:
            results[name] = "Skipped"
            return
        if run.fired and "Failed" in scope.around:
            run.ignored[unit.id] = Loss("condition", "graph", unit.cond_line, f"Job `{name}` has a condition of its own. "
                                        "On Azure it replaces the built-in succeeded().", unit.id)  # fmt: skip
        if stage_starts is None:
            starts = None
        run.units[unit.id] = starts
        if block(unit, run):
            results[name] = "Failed"
            return
        run.certain, scope.in_steps = starts, True
        failed = self.run_steps(unit, run, scope)
        run.certain = True
        if failed is not False and unit.tolerate is not None:
            if scope.flag(unit.tolerate):
                if run.fired:
                    run.lose("job_continue", "job", unit.tolerate_line, f"Job `{name}` may fail. It ends as succeeded "
                             "with issues, and that counts as succeeded.")  # fmt: skip
                failed = False
            elif scope.flag(unit.tolerate) is None:
                failed = None
        results[name] = "unknown" if starts is None or failed is None else "Failed" if failed else "Succeeded"
        scope.results = results


def _sum(results: list[str]) -> str:
    if "Failed" in results:
        return "Failed"
    if "unknown" in results:
        return "unknown"
    return "Skipped" if results and all(r == "Skipped" for r in results) else "Succeeded"


class Azure(Pipeline):
    system, label = "azure", "Azure DevOps"

    def __init__(self, text, known, doc=None):
        super().__init__(text, known)
        self.doc = doc if doc is not None else yamlpos.load(text)
        self.parameters = {}
        self.choices = {}
        listed = self.doc.get("parameters")
        if isinstance(listed, dict):
            self.parameters = dict(listed)
        for item in yamlpos.listed(listed) if not isinstance(listed, dict) else []:
            if isinstance(item, dict) and item.get("name"):
                value = item.get("default", False if item.get("type") == "boolean" else "")
                self.parameters[str(item["name"])] = value
                options = [not value] if isinstance(value, bool) else [str(v) for v in yamlpos.listed(item.get("values"))]
                self.choices[str(item["name"])] = [o for o in options if o != value][:4]
        self.variables = {}
        listed = self.doc.get("variables")
        if isinstance(listed, dict):
            self.variables = {str(k): v for k, v in listed.items() if not isinstance(v, (dict, list))}
        for item in listed if isinstance(listed, list) else []:
            if isinstance(item, dict) and item.get("name"):
                self.variables[str(item["name"])] = item.get("value")
        self.conditions = [expr.parse(c, 1) for c in self.find_conditions(self.doc)]
        self.asked = {}
        for node in self.conditions:
            for part in expr.walk(node):
                if part.kind == "call" and part.value.lower() in ("eq", "ne") and len(part.args) == 2:
                    for a, b in (part.args, part.args[::-1]):
                        if a.kind == "name" and b.kind == "text" and re.fullmatch(r"variables\.\w+", a.value):
                            name = a.value.removeprefix("variables.")
                            if name not in self.variables:
                                self.asked.setdefault(name, b.value)
        self.per_route = "${{" in text

    def find_conditions(self, node) -> list[str]:
        found = []
        if isinstance(node, dict):
            for key, value in node.items():
                if key == "condition" and isinstance(value, str) and "${{" not in value:
                    found.append(value)
                inner = re.fullmatch(r"\$\{\{\s*(?:else)?if\s+(.*?)\s*\}\}", str(key), re.S)
                if inner:
                    found.append(inner.group(1))
                found += self.find_conditions(value)
        elif isinstance(node, list):
            for value in node:
                found += self.find_conditions(value)
        return found

    def key(self, route):
        return route if self.per_route else None

    def routes(self):
        trigger = self.doc.get("trigger", True)
        rules = trigger if isinstance(trigger, dict) else {}
        wanted = trigger if isinstance(trigger, list) else rules.get("branches")
        include, exclude = _filters(wanted)
        names = branches(self.text, include + [n for n in literals(self.conditions, BRANCH_NAMES) if "tags/" not in n])
        found = []
        off = trigger is None or str(trigger).lower() == "none"
        if isinstance(trigger, str) and not off:
            include = [str(trigger)]
        if not off:
            only_tags = "tags" in rules and "branches" not in rules
            for name in names:
                inside = not include or any(expr.glob(name, p.removeprefix("refs/heads/"), True) for p in include)
                if inside and not only_tags and not any(expr.glob(name, p.removeprefix("refs/heads/"), True) for p in exclude):
                    found.append(Route(f"push to {name}", "push", name))
            if "tags" in rules:
                tags, _ = _filters(rules["tags"])
                tag = re.sub(r"\*+", "1", (tags or ["v1.0.0"])[0].removeprefix("refs/tags/"))
                found.append(Route(f"tag {tag}", "tag", tag))
        if self.doc.get("schedules"):
            found.append(Route("on schedule", "schedule", names[0]))
        found.append(Route("manual run", "manual", names[0]))
        for name, options in self.choices.items():
            for value in options:
                shown = str(value).lower() if isinstance(value, bool) else value
                found.append(Route(f"manual run, {name} = {shown}", "manual", names[0], ((name, value),)))
        for name, value in list(self.asked.items())[:4]:
            shown = str(value).lower() if isinstance(value, bool) else value
            found.append(Route(f"manual run, variable {name} = {shown}", "manual", names[0], ((name, value),)))
        found.append(Route("manual run from feature/x", "manual", "feature/x"))
        return found

    # Template expressions are filled in before the run, so each route can have its own jobs

    def fill(self, node, scope: Scope, unread: list):
        if isinstance(node, yamlpos.Map):
            found = yamlpos.Map(node.line)
            taken = None
            for key, value in node.items():
                line = node.at(key)
                rule = re.fullmatch(r"\$\{\{\s*(if|elseif|else|insert|each)\b(.*?)\}\}", str(key), re.S)
                if not rule:
                    new = self.fill(key, scope, unread) if "${{" in str(key) else key
                    found[new] = self.fill(value, scope, unread)
                    found.key_lines[new] = line
                    continue
                word, rest = rule.groups()
                if word == "each":
                    unread.append(Unread(line, "A loop in a template expression is not filled in.", True))
                    continue
                if word == "if":
                    taken = scope.test(expr.parse(rest, line))
                elif word == "elseif":
                    taken = "done" if taken in (True, "done") else scope.test(expr.parse(rest, line))
                elif word == "else":
                    taken = "done" if taken in (True, "done") else None if taken is None else True
                else:
                    taken = True
                if taken is None:
                    unread.append(Unread(line, "A template condition depends on something the file does not say.", True))
                if taken is True:
                    inner = self.fill(value, scope, unread)
                    if isinstance(inner, yamlpos.Map):
                        found.update(inner)
                        found.key_lines.update(inner.key_lines)
                    else:
                        found[key] = inner
                        found.key_lines[key] = line
            return found
        if isinstance(node, list):
            found = yamlpos.Seq(getattr(node, "line", 1))
            taken = None
            for item in node:
                keys = list(item) if isinstance(item, yamlpos.Map) else []
                rule = re.match(r"\$\{\{\s*(if|elseif|else|each)\b(.*?)\}\}$", str(keys[0]), re.S) if len(keys) == 1 else None
                if not rule:
                    found.append(self.fill(item, scope, unread))
                    continue
                word, rest = rule.groups()
                line = item.at(keys[0])
                if word == "each":
                    unread.append(Unread(line, "A loop in a template expression is not filled in.", True))
                    continue
                if word != "if" and taken in (True, "done"):
                    taken = "done"
                elif word == "else":
                    taken = None if taken is None else True
                else:
                    taken = scope.test(expr.parse(rest, line))
                if taken is None:
                    unread.append(Unread(line, "A template condition depends on something the file does not say.", True))
                if taken is True:
                    inner = self.fill(item[keys[0]], scope, unread)
                    found.extend(inner if isinstance(inner, list) else [inner])
            return found
        if isinstance(node, str) and "${{" in node:
            new = yamlpos.Text(SPLIT.sub(lambda m: self.shown(m.group(1), scope), node))
            new.line, new.literal = getattr(node, "line", 1), getattr(node, "literal", False)
            return new
        return node

    @staticmethod
    def shown(source: str, scope: Scope) -> str:
        try:
            value = scope.value(expr.parse(source))
        except ReadError:
            value = UNKNOWN
        return "?" if value is UNKNOWN else str(value)

    def build(self, route):
        unread: list[Unread] = []
        scope = Scope(route, {**self.parameters, **route.switch}, self.variables)
        scope.asked = tuple(self.asked)
        doc = self.fill(self.doc, scope, unread) if self.per_route else self.doc
        if doc.get("extends"):
            unread.append(Unread(doc.at("extends"), "The pipeline extends a template in another file.", True))
        stages = doc.get("stages")
        if stages is None:
            stages = [doc]
        if not isinstance(stages, list):
            raise ReadError("`stages` must be a list.", self.doc.at("stages"))
        found, units, earlier = [], [], None
        for number, stage in enumerate(stages):
            if not isinstance(stage, yamlpos.Map):
                raise ReadError("Each stage must have keys of its own.", self.doc.at("stages"))
            if stage.get("template"):
                unread.append(Unread(stage.at("template"), f"The stage template `{stage['template']}` is another file.", True))
                continue
            name = str(stage.get("stage") or f"stage{number + 1}")
            if stage is doc:
                name = "pipeline"
            needs = [str(n) for n in yamlpos.listed(stage.get("dependsOn")) if n] if "dependsOn" in stage else (
                [earlier] if earlier else [])  # fmt: skip
            earlier = name
            own = stage is not doc
            entry = {"name": name, "needs": needs, "cond_line": stage.at("condition") if own else 1, "line": stage.line,
                     "cond": self.condition(stage) if own else None, "units": [],
                     "depends_line": stage.at("dependsOn") if "dependsOn" in stage and own else 0}  # fmt: skip
            found.append(entry)
            jobs = stage.get("jobs")
            if jobs is None:
                jobs = [stage] if stage.get("steps") is not None else []
            if not isinstance(jobs, list) or not all(isinstance(j, yamlpos.Map) for j in jobs):
                raise ReadError(f"The jobs of stage `{name}` must be a list.", stage.at("jobs"))
            for index, job in enumerate(jobs):
                unit = self.job(entry, job, index, job is stage, unread)
                if unit:
                    entry["units"].append(unit)
                    units.append(unit)
        if not units and not unread:
            raise ReadError("The file has no steps, jobs or stages.")
        found = _ordered(found, "name", "needs")
        for entry in found:
            names = {u.extra["job"] for u in entry["units"]}
            before = _closure({u.extra["job"]: [n for n in u.extra["needs"] if n in names] for u in entry["units"]})
            entry["units"] = [e["unit"] for e in _ordered(
                [{"name": u.extra["job"], "needs": [n for n in u.extra["needs"] if n in names], "unit": u}
                 for u in entry["units"]], "name", "needs")]  # fmt: skip
            for unit in entry["units"]:
                unit.extra["before"] = before[unit.extra["job"]]
        reach = _closure({e["name"]: e["needs"] for e in found})
        last = {e["name"]: [u.id for u in e["units"]] for e in found}
        for entry in found:
            entry["before"] = reach[entry["name"]]
            for unit in entry["units"]:
                unit.needs = [f"{entry['name']}.{n}" for n in unit.extra["before"]]
                unit.needs += [u for s in entry["before"] for u in last[s]]
        graph = AzureGraph(units, "azure", self.known, unread)
        graph.stages = found
        graph.scope_parts = ({**self.parameters}, self.variables, tuple(self.asked))
        for unit in units:
            if unit.environment and any(u is unit for _, u in graph.production.values()):
                held = unit.environment in self.known.protected
                graph.controls.append(Control(
                    "approval", unit.environment_line, f"environment {unit.environment}", held,
                    "" if held else f"The file names the environment `{unit.environment}`. In estate.yaml it has no "
                    "approval check, so Azure starts the job at once.", unit=unit.id))  # fmt: skip
        return graph

    @staticmethod
    def condition(where: yamlpos.Map):
        value = where.get("condition")
        if value is None:
            return None
        if isinstance(value, bool):
            return expr.Node("text", value)
        return expr.parse(str(value), where.at("condition"))

    def job(self, stage: dict, job: yamlpos.Map, index: int, alone: bool, unread: list) -> Unit | None:
        if job.get("template"):
            unread.append(Unread(job.at("template"), f"The job template `{job['template']}` is another file.", True))
            return None
        name = "job" if alone else str(job.get("job") or job.get("deployment") or f"job{index + 1}")
        place, place_line = job.get("environment"), job.at("environment")
        if isinstance(place, dict):
            place_line, place = place.at("name"), place.get("name")
        if "deployment" not in job:
            place = None
        unit = Unit(f"{stage['name']}.{name}", job.line, str(job.get("displayName") or name),
                    cond=None if alone else self.condition(job), cond_line=job.at("condition"),
                    tolerate=job.get("continueOnError"), tolerate_line=job.at("continueOnError"),
                    environment=str(place).split(".")[0] if place else None, environment_line=place_line,
                    stage=stage["name"])  # fmt: skip
        needs = [str(n) for n in yamlpos.listed(job.get("dependsOn")) if n] if not alone else []
        unit.extra = {"job": name, "needs": needs}
        steps = job.get("steps")
        if "deployment" in job:
            steps = []
            strategy = job.get("strategy")
            for kind in (strategy or {}).values() if isinstance(strategy, dict) else []:
                for hook in ("preDeploy", "deploy", "routeTraffic", "postRouteTraffic"):
                    part = kind.get(hook) if isinstance(kind, dict) else None
                    if isinstance(part, dict):
                        steps += yamlpos.listed(part.get("steps"))
        for step in yamlpos.listed(steps):
            if not isinstance(step, yamlpos.Map):
                raise ReadError(f"A step of `{name}` is not a set of keys.", job.line)
            unit.steps.append(self.step(step, unread))
        return unit

    def step(self, step: yamlpos.Map, unread: list) -> Step:
        found = Step(step.line, str(step.get("displayName") or ""), cond=self.condition(step), cond_line=step.at("condition"),
                     tolerate=step.get("continueOnError"), tolerate_line=step.at("continueOnError"),
                     id=step.get("name"))  # fmt: skip
        for key in ("script", "bash", "pwsh", "powershell"):
            if step.get(key) is not None:
                return self.shell(found, step[key], step.at(key), key in ("pwsh", "powershell"))
        if step.get("template"):
            unread.append(Unread(step.at("template"), f"The step template `{step['template']}` is another file."))
        if step.get("task"):
            task = str(step["task"])
            inputs = step.get("inputs") if isinstance(step.get("inputs"), yamlpos.Map) else yamlpos.Map(step.line)
            key = SHELL_TASKS.get(task.split("@")[0].lower())
            if key and inputs.get(key) is not None:
                power = "powershell" in task.lower() or str(inputs.get("scriptType", "")).lower() in ("ps", "pscore")
                return self.shell(found, inputs[key], inputs.at(key), power)
            found.call = Atom(step.at("task"), " ".join([task, *(f"{k}={v}" for k, v in inputs.items())]), call=task,
                              inputs=inputs)  # fmt: skip
        return found

    @staticmethod
    def shell(found: Step, value, line: int, power: bool) -> Step:
        macros = set(re.findall(r"\$\(([\w.]+)\)", str(value)))
        text = yamlpos.Text(re.sub(r"\$\(([\w.]+)\)", r"${\1}", str(value)))
        text.line, text.literal = getattr(value, "line", line), getattr(value, "literal", False)
        found.script, found.mode, found.script_line = script_of(text, line, power), LOOSE, line
        for atom in found.script.atoms:  # shown as the file writes it
            atom.text = re.sub(r"\$\{([\w.]+)\}", lambda m: f"$({m[1]})" if m[1] in macros else m[0], atom.text)
        return found


def _filters(value) -> tuple[list[str], list[str]]:
    if isinstance(value, dict):
        return [str(v) for v in yamlpos.listed(value.get("include"))], [str(v) for v in yamlpos.listed(value.get("exclude"))]
    return [str(v) for v in yamlpos.listed(value)], []


def _closure(needs: dict[str, list[str]]) -> dict[str, list[str]]:
    found: dict[str, list[str]] = {}
    for name in needs:
        seen, todo = [], list(needs[name])
        while todo:
            one = todo.pop()
            if one not in seen and one in needs:
                seen.append(one)
                todo += needs[one]
        found[name] = seen
    return found


def _ordered(entries: list[dict], name: str, needs: str) -> list[dict]:
    known, done, rest = {e[name] for e in entries}, [], list(entries)
    if len(known) != len(entries):
        raise ReadError("Two stages or two jobs of one stage have the same name.")
    for entry in entries:
        for need in entry[needs]:
            if need not in known:
                raise ReadError(f"`{entry[name]}` waits for `{need}`, which is not in the file.", entry.get("line"))
    while rest:
        ready = [e for e in rest if all(n in {d[name] for d in done} for n in e[needs])]
        if not ready:
            raise ReadError(f"`{rest[0][name]}` waits for itself.", rest[0].get("line"))
        done += ready
        rest = [e for e in rest if e not in ready]
    return done


