"""GitLab CI: stages in a row or `needs`, jobs that may fail, manual jobs, and scripts with pipefail."""

from __future__ import annotations

import re

from . import expr, yamlpos
from .errors import ReadError
from .expr import UNKNOWN
from .graph import Graph, Pipeline, Unread, branches, literals, run_step, script_of
from .model import Atom, Control, Loss, Route, Run, Step, Unit
from .shell import Mode, Script

STRICT = Mode(True, True, "The GitLab runner runs this script with errexit and pipefail")
GLOBAL = {"stages", "variables", "default", "include", "workflow", "image", "services", "before_script", "after_script",
          "cache", "types", "spec"}  # fmt: skip
STAGES = ["build", "test", "deploy"]
APPROVE = re.compile(r"approv|sign|confirm|gate|hold|go-?live|release", re.I)
GOOD = {"success", "allowed", "absent", "optional", "idle"}
REFS = ("$CI_COMMIT_BRANCH", "$CI_COMMIT_REF_NAME")


class Scope(expr.Scope):
    loose = False

    def __init__(self, route: Route, variables: dict, main: str):
        self.route, self.variables, self.main = route, variables, main

    def name(self, path: str):
        if not path.startswith("$"):
            return UNKNOWN
        name, route = path[1:], self.route
        known = {
            "CI_COMMIT_BRANCH": route.branch,
            "CI_COMMIT_REF_NAME": route.ref,
            "CI_COMMIT_REF_SLUG": route.ref.replace("/", "-"),
            "CI_COMMIT_TAG": route.ref if route.event == "tag" else None,
            "CI_DEFAULT_BRANCH": self.main,
            "CI_PIPELINE_SOURCE": {"manual": "web", "schedule": "schedule"}.get(route.event, "push"),
            "CI_MERGE_REQUEST_ID": None,
            "CI_MERGE_REQUEST_IID": None,
            "CI_OPEN_MERGE_REQUESTS": None,
            "CI_DEPLOY_FREEZE": None,
        }
        if name in known:
            return known[name]
        if name in route.switch:
            return route.switch[name]
        value = self.variables.get(name, UNKNOWN if name.startswith("CI_") else None)
        if isinstance(value, dict):
            value = value.get("value", "")
        return str(value).lower() if isinstance(value, bool) else value if value is None or value is UNKNOWN else str(value)

    def test(self, node):
        value = self.value(node)
        return None if value is UNKNOWN else value not in (None, "", False)


class GitLabGraph(Graph):
    pipeline: GitLab

    def ran(self, run, control):
        return run.units.get(control.unit, False) if control.unit else run.ran.get(control.atom, False)

    def run(self, route, probe, clock=None):
        run = Run(probe, clock)
        pipeline = self.pipeline
        begins = pipeline.created(route, run)
        if begins is False:
            return run
        plans = {u.id: pipeline.plan(u, route, run) for u in self.units.values()}
        for unit in self.units.values():
            if plans[unit.id][0] == "absent":
                continue
            for need in unit.extra["needs"] or []:
                if plans[need["job"]][0] == "absent" and not need["optional"]:
                    return Run(probe, clock)  # GitLab refuses to create this pipeline
        for unit in self.units.values():
            self.job(unit, plans[unit.id], begins, run)
        return run

    def job(self, unit: Unit, plan: tuple, begins: bool | None, run: Run) -> None:
        when, may_fail, may_fail_line, sure = plan
        results = run.results
        if when == "absent":
            results[unit.id] = "absent"
            return
        before = [results[n] for n in unit.needs]
        red = "failure" in before
        if when == "always":
            starts = True
        elif when == "on_failure":
            starts = True if red else None if "unknown" in before else False
        else:
            bad = [b for b in before if b not in GOOD and b != "unknown"]
            starts = False if bad else None if "unknown" in before else True
        if starts is False:
            results[unit.id] = "idle" if when == "on_failure" else "skipped"
            return
        if red and run.fired:
            run.ignored[unit.id] = Loss("condition", "graph", unit.cond_line, f"`when: {when}` starts `{unit.id}` also "
                                        "when a job before it is red.", unit.id)  # fmt: skip
        if not (sure and begins):
            starts = None
        probe = run.probe
        guarded = unit.environment in self.known.protected
        if when == "manual" or guarded:
            run.units[unit.id] = starts
            if probe and probe.unit == unit.id:
                run.fired = True
                if may_fail and not guarded:
                    run.lose("manual_optional", "job", unit.cond_line, f"`{unit.id}` is a manual job that may be left "
                             "alone: allow_failure is on by default when `when: manual` stands outside `rules`. GitLab "
                             "does not wait for the click." if may_fail_line == 0 else
                             f"`{unit.id}` is a manual job with allow_failure on, so GitLab does not wait for the click.")  # fmt: skip
                    results[unit.id] = "optional"
                else:
                    results[unit.id] = "waiting"
                return
        run.certain = starts
        status = 0
        for step in unit.steps:
            status = run_step(step, run)
            if status != 0:
                break
        run.certain = True
        if status == 0:
            results[unit.id] = "success"
        elif may_fail == "codes":
            run.doubt(may_fail_line, "allow_failure lists exit codes, and the exit code of a finding is not in the file.")
            results[unit.id] = "unknown"
        elif may_fail:
            if run.fired:
                run.lose("job_continue", "job", may_fail_line or unit.line, f"`allow_failure` lets job `{unit.id}` fail. It "
                         "ends with an orange mark, and the next stage starts.")  # fmt: skip
            results[unit.id] = "allowed"
        else:
            results[unit.id] = "failure" if status == 1 else "unknown"
        if starts is None and results[unit.id] in ("success", "failure"):
            results[unit.id] = "unknown"


class GitLab(Pipeline):
    system, label = "gitlab", "GitLab CI"

    def __init__(self, text, known, doc=None):
        super().__init__(text, known)
        self.doc = doc if doc is not None else yamlpos.load(text)
        self.stages = [".pre", *(str(s) for s in yamlpos.listed(self.doc.get("stages")) or STAGES), ".post"]
        self.variables = self.doc.get("variables") if isinstance(self.doc.get("variables"), dict) else {}
        self.jobs = {}
        for name in self.doc:
            if name in GLOBAL or str(name).startswith(".") or not isinstance(self.doc[name], yamlpos.Map):
                continue
            self.jobs[str(name)] = self.extended(name, ())
        self.jobs = {n: j for n, j in self.jobs.items() if {"script", "trigger", "run"} & set(j)}
        if not self.jobs:
            raise ReadError("The file has no job with a script.")
        self.nodes = []
        for where in [*self.jobs.values(), self.doc.get("workflow")]:
            for rule in yamlpos.listed(where.get("rules")) if isinstance(where, dict) else []:
                if isinstance(rule, yamlpos.Map) and rule.get("if") is not None:
                    self.nodes.append(expr.parse(str(rule["if"]), rule.at("if")))
        self.asked: dict[str, str] = {}
        for node in self.nodes:
            for part in expr.walk(node):
                if part.kind == "name" and part.value.startswith("$") and not part.value.startswith("$CI_"):
                    self.asked.setdefault(part.value[1:], "true")
                if part.kind == "op" and part.value in ("==", "!=") and part.args[0].kind == "name" and (
                    part.args[1].kind == "text" and not part.args[0].value.startswith("$CI_") and part.args[1].value
                ):  # fmt: skip
                    self.asked[part.args[0].value.lstrip("$")] = str(part.args[1].value)
        names = literals(self.nodes, REFS)
        self.names = branches(text, names + [str(o) for j in self.jobs.values() for o in self.refs(j.get("only"))
                                             if re.fullmatch(r"[\w./-]+", str(o)) and o not in KINDS])  # fmt: skip

    @staticmethod
    def refs(value) -> list:
        return yamlpos.listed(value.get("refs")) if isinstance(value, dict) else yamlpos.listed(value)

    def extended(self, name: str, seen: tuple) -> yamlpos.Map:
        job = self.doc.get(name)
        if not isinstance(job, yamlpos.Map):
            raise ReadError(f"`extends` names `{name}`, which is not in the file.")
        if name in seen or len(seen) > 10:
            raise ReadError(f"`{name}` extends itself.", job.line)
        found = yamlpos.Map(job.line)
        for parent in yamlpos.listed(job.get("extends")):
            if parent not in self.doc and self.doc.get("include"):
                continue
            _merge(found, self.extended(str(parent), (*seen, name)))
        _merge(found, job)
        return found

    def routes(self):
        found = [Route(f"push to {n}", "push", n) for n in self.names]
        found.append(Route("tag v1.0.0", "tag", "v1.0.0"))
        if "schedule" in self.text:
            found.append(Route("on schedule", "schedule", self.names[0]))
        found.append(Route("manual run", "manual", self.names[0]))
        for name, value in list(self.asked.items())[:4]:
            current = self.variables.get(name)
            current = current.get("value") if isinstance(current, dict) else current
            if str(current).lower() != value.lower():
                found.append(Route(f"manual run, {name} = {value}", "manual", self.names[0], ((name, value),)))
        return found

    def scope(self, route: Route, variables=None) -> Scope:
        return Scope(route, {**self.variables, **(variables if isinstance(variables, dict) else {})}, self.names[0])

    def created(self, route: Route, run: Run) -> bool | None:
        workflow = self.doc.get("workflow")
        rules = workflow.get("rules") if isinstance(workflow, dict) else None
        if not rules:
            return True
        when, _, _, sure = self.match(rules, self.scope(route), "on_success", run)
        return False if when == "absent" else True if sure else None

    def match(self, rules, scope: Scope, default: str, run: Run) -> tuple:
        """The first rule that matches decides: (when, allow_failure or None, its line, certain)."""
        sure = True
        for rule in yamlpos.listed(rules):
            if isinstance(rule, str):
                continue
            if not isinstance(rule, yamlpos.Map):
                raise ReadError("Each rule must have keys of its own.")
            holds = True
            if rule.get("if") is not None:
                holds = scope.test(expr.parse(str(rule["if"]), rule.at("if")))
            if holds is not False and ({"changes", "exists"} & set(rule)):
                holds = None
            if holds is False:
                continue
            if holds is None:
                sure = False
                run.doubt(rule.line, "This rule depends on the changed files or on a variable the file does not set.")
            when = str(rule.get("when") or default)
            return ("absent" if when == "never" else when, rule.get("allow_failure"), rule.at("allow_failure"), sure)
        return "absent", None, 0, sure

    def plan(self, unit: Unit, route: Route, run: Run) -> tuple:
        job = unit.extra["map"]
        own_when = str(job.get("when") or "on_success")
        own = job.get("allow_failure")
        line = job.at("allow_failure") if "allow_failure" in job else 0
        if "rules" in job:
            when, allowed, allowed_line, sure = self.match(job["rules"], self.scope(route, job.get("variables")), own_when, run)
            if allowed is None:
                allowed, allowed_line = own, line
        else:
            when, allowed, allowed_line, sure = own_when, own, line, True
            if not self.only(job, route):
                when = "absent"
            if allowed is None and when == "manual":
                allowed = True
        if when == "never":
            when = "absent"
        if isinstance(allowed, dict):
            allowed = "codes"
        return when, allowed or False, allowed_line, sure

    def only(self, job: yamlpos.Map, route: Route) -> bool:
        def listed(value) -> bool:
            for ref in self.refs(value):
                ref = str(ref)
                kind = {"tags": route.event == "tag", "branches": route.event != "tag", "web": route.event == "manual",
                        "pushes": route.event in ("push", "tag"), "schedules": route.event == "schedule"}  # fmt: skip
                if ref in kind:
                    if kind[ref]:
                        return True
                elif ref.startswith("/"):
                    if expr.pattern_match(route.ref, ref):
                        return True
                elif ref == route.ref:
                    return True
            return False

        if "only" in job and self.refs(job["only"]) and not listed(job["only"]):
            return False
        return not ("except" in job and listed(job["except"]))

    def build(self, route):
        unread: list[Unread] = []
        units = []
        for name, job in self.jobs.items():
            units.append(self.job(name, job, unread))
        for item in yamlpos.listed(self.doc.get("include")):
            line = item.line if isinstance(item, yamlpos.Map) else self.doc.at("include")
            template = str(item.get("template", "")) if isinstance(item, yamlpos.Map) else ""
            if re.search(r"SAST|Dependency-Scanning|Container-Scanning", template) and "IaC" not in template:
                line = item.at("template")
                atom = Atom(line, template, call=template)
                unit = Unit(re.sub(r".*/|(\.latest)?\.gitlab-ci\.yml", "", template).lower(), line, stage="test",
                            steps=[Step(line, template, call=atom)])  # fmt: skip
                unit.extra = {"map": yamlpos.Map(line), "needs": None}
                if "test" in self.stages and unit.id not in self.jobs:
                    unit.extra["map"]["allow_failure"] = True
                    units.append(unit)
            else:
                unread.append(Unread(line, "The file includes another file.", True))
        ids = {u.id for u in units}
        for unit in units:
            needs = unit.extra["needs"]
            if needs is None:
                place = self.stages.index(unit.stage)
                unit.needs = [u.id for u in units if self.stages.index(u.stage) < place]
            else:
                unit.extra["needs"] = [n for n in needs if n["job"] in ids or not n["optional"]]
                unit.needs = [n["job"] for n in unit.extra["needs"]]
        graph = GitLabGraph(units, "gitlab", self.known, unread)
        graph.pipeline = self
        targets = {u.id for _, u in graph.production.values()}
        for unit in units:
            job = unit.extra["map"]
            rules = [r for r in yamlpos.listed(job.get("rules")) if isinstance(r, yamlpos.Map)]
            manual = [r.at("when") for r in rules if r.get("when") == "manual"]
            if job.get("when") == "manual":
                manual.append(job.at("when"))
            leads = any(unit.id in graph.ancestors[t] or self.stages.index(unit.stage) < self.stages.index(
                graph.units[t].stage) for t in targets)  # fmt: skip
            guarded = unit.id in targets and unit.environment in self.known.protected
            if manual:
                unit.cond_line = manual[0]
            if (manual and (unit.id in targets or (leads and APPROVE.search(unit.id)))) or guarded:
                line = manual[0] if manual else unit.environment_line
                graph.controls.append(Control("approval", line, f"manual job {unit.id}" if manual else
                                              f"environment {unit.environment}", True, "", unit=unit.id))  # fmt: skip
        return graph

    def job(self, name: str, job: yamlpos.Map, unread: list) -> Unit:
        default = self.doc.get("default") if isinstance(self.doc.get("default"), dict) else {}
        stage = str(job.get("stage") or "test")
        if stage not in self.stages:
            raise ReadError(f"Job `{name}` is in stage `{stage}`, which `stages` does not list.", job.at("stage"))
        place, line = job.get("environment"), job.at("environment")
        if isinstance(place, dict):
            line = place.at("name")
            place = None if place.get("action") in ("stop", "prepare", "verify", "access") else place.get("name")
        unit = Unit(name, self.doc.at(name), cond_line=job.at("when"), stage=stage,
                    environment=str(place) if place else None, environment_line=line)  # fmt: skip
        needs = None
        if job.get("needs") is not None:
            needs = []
            for need in yamlpos.listed(job["needs"]):
                if isinstance(need, dict):
                    if need.get("job") and not need.get("pipeline") and not need.get("project"):
                        needs.append({"job": str(need["job"]), "optional": bool(need.get("optional"))})
                else:
                    needs.append({"job": str(need), "optional": False})
        unit.extra = {"map": job, "needs": needs, "needs_line": job.at("needs") if "needs" in job else 0}
        if "trigger" in job:
            unread.append(Unread(job.at("trigger"), f"Job `{name}` starts another pipeline.", True))
            unit.steps.append(Step(job.at("trigger"), name, call=Atom(job.at("trigger"), f"trigger {name}", call=name)))
            return unit
        body, atoms, script_line = [], [], job.at("script")
        before = job.get("before_script", default.get("before_script", self.doc.get("before_script")))
        for entry in self.flat(before, 0) + self.flat(job.get("script"), 0):
            part = script_of(entry, script_line)
            body += part.body
            atoms += part.atoms
        unit.steps.append(Step(script_line, name, script=Script(body, atoms, script_line, ""), mode=STRICT,
                               script_line=script_line))  # fmt: skip
        return unit

    def flat(self, value, depth: int) -> list:
        if depth > 10:
            raise ReadError("The script lists are nested too deeply.")
        if isinstance(value, yamlpos.Reference):
            target = self.doc
            for key in value:
                target = target.get(key) if isinstance(target, dict) else None
            return self.flat(target, depth + 1)
        if isinstance(value, list):
            return [e for v in value for e in self.flat(v, depth + 1)]
        if value is None:
            return []
        if isinstance(value, dict):
            raise ReadError("A script line is read as a key and a value. Put it in quotes.", value.line)
        return [value]


KINDS = {"branches", "tags", "merge_requests", "web", "pushes", "schedules", "api", "triggers", "pipelines", "external"}


def _merge(into: yamlpos.Map, other: yamlpos.Map) -> None:
    for key, value in other.items():
        if isinstance(value, yamlpos.Map) and isinstance(into.get(key), yamlpos.Map):
            inner = yamlpos.Map(value.line)
            _merge(inner, into[key])
            _merge(inner, value)
            value = inner
        into[key] = value
        into.key_lines[key] = other.at(key)
