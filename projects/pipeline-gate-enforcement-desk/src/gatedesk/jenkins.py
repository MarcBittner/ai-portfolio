"""Declarative Jenkinsfiles: stages in a row, `sh` with -e, and blocks that swallow a failure."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from . import expr, groovy
from .errors import ReadError
from .expr import UNKNOWN
from .graph import Graph, Pipeline, Unread, branches, run_step, script_of
from .groovy import Body, Statement
from .model import Atom, Loss, Route, Run, Step, Unit, both, either, negate
from .shell import Mode
from .yamlpos import Text

ERREXIT = Mode(True, False, "Jenkins runs this script with `sh -xe`, without pipefail")
QUIET = {"echo", "checkout", "stash", "unstash", "archiveArtifacts", "cleanWs", "deleteDir", "publishHTML", "slackSend",
         "mail", "emailext", "sleep", "milestone", "git", "tool", "writeFile", "readFile", "fileExists", "readJSON",
         "readYaml", "println", "return", "def", "copyArtifacts", "fingerprint", "properties", "library", "isUnix", "pwd",
         "recordIssues", "office365ConnectorSend", "currentBuild.description", "currentBuild.displayName"}  # fmt: skip
TRANSPARENT = {"script", "steps", "dir", "withCredentials", "withEnv", "withSonarQubeEnv", "container", "timeout", "retry",
               "node", "stage", "lock", "ansiColor", "timestamps", "sshagent", "wrap", "configFileProvider", "ws", "withAWS",
               "withKubeConfig", "nodejs", "withMaven", "parallel", "throttle", "docker.withRegistry"}  # fmt: skip
WORSE = {"SUCCESS": 0, "UNSTABLE": 1, "FAILURE": 2}


@dataclass
class Node:
    kind: str
    line: int
    step: Step | None = None
    children: list = field(default_factory=list)
    other: list = field(default_factory=list)
    end: list = field(default_factory=list)
    cond: str = ""
    result: str = ""
    target: str | None = None


@dataclass
class Stage:
    name: str
    line: int
    when: list[Statement] = field(default_factory=list)
    when_line: int = 0
    unit: Unit | None = None
    body: list[Node] = field(default_factory=list)
    post: dict[str, list[Node]] = field(default_factory=dict)
    children: list[Stage] = field(default_factory=list)
    parallel: bool = False


class Scope(expr.Scope):
    loose = False

    def __init__(self, route: Route, params: dict, environment: dict):
        self.route = route
        self.params = {**params, **route.switch}
        self.environment = environment
        self.names: dict[str, object] = {}
        self.build = "SUCCESS"

    def name(self, path: str):
        route = self.route
        if path.startswith("params."):
            return self.params.get(path.removeprefix("params."))
        if path in ("currentBuild.result", "currentBuild.currentResult"):
            if self.build is None:
                return UNKNOWN
            return None if self.build == "SUCCESS" and path.endswith(".result") else self.build
        bare = path.removeprefix("env.")
        known = {"BRANCH_NAME": route.ref, "GIT_BRANCH": route.ref, "CHANGE_ID": None, "CHANGE_TARGET": None,
                 "TAG_NAME": route.ref if route.event == "tag" else None}  # fmt: skip
        if bare in known:
            return known[bare]
        if path in self.names:
            return self.names[path]
        return self.environment.get(bare, UNKNOWN)

    def call(self, path: str, args: list):
        owner, _, method = path.rpartition(".")
        if owner:
            value = self.name(owner)
            if method.lower() in expr.TEXT_CALLS and value is not UNKNOWN:
                return expr.text_call(method.lower(), [value, *args])
            if method in ("toBoolean", "trim", "toString", "toLowerCase") and value is not UNKNOWN:
                return str(value).lower() == "true" if method == "toBoolean" else value
            if method in ("equals", "matches") and len(args) == 1:
                return expr.of(self.equal(value, args[0]) if method == "equals" else
                               expr.pattern_match(value, f"^(?:{args[0]})$"))  # fmt: skip
        return UNKNOWN

    def ask(self, source: str) -> bool | None:
        try:
            return self.test(expr.parse(source.strip().removeprefix("return ").strip()))
        except ReadError:
            return None


class JenkinsGraph(Graph):
    pipeline: Jenkins

    def run(self, route, probe, clock=None):
        run = Run(probe, clock)
        self.scope = Scope(route, self.pipeline.params, self.pipeline.environment)
        error: bool | None = False
        for stage in self.pipeline.stages:
            error = self.stage(stage, error, run)
        if self.pipeline.post is not None:
            self.after(self.pipeline.post, error, run)
        return run

    def stage(self, stage: Stage, error: bool | None, run: Run) -> bool | None:
        """Runs one stage and says whether the build has an error after it."""
        scope = self.scope
        if error is True:
            return True
        if self.pipeline.stops_unstable and scope.build != "SUCCESS":
            if scope.build == "UNSTABLE":
                return error
            if scope.build is None:
                error = None
        starts = self.when(stage.when, run)
        if starts is None:
            run.doubt(stage.when_line, "The `when` block asks for something that is only known during a run.")
        if starts is False:
            return error
        sure = run.certain
        run.certain = both(sure, both(starts, True if error is False else None))
        if stage.children:
            inner = error
            for child in stage.children:
                got = self.stage(child, error if stage.parallel else inner, run)
                inner = either(inner, got) if stage.parallel else got
        else:
            if stage.unit:
                run.units[stage.unit.id] = run.certain
            raised = self.body(stage.body, run)
            inner = either(error, raised)
        self.after(stage, inner, run)
        run.certain = sure
        if starts is None and inner is True:
            inner = None
        return inner

    def after(self, stage: Stage, error: bool | None, run: Run) -> None:
        build = "FAILURE" if error is True else None if error is None else self.scope.build
        names = {"always": True, "cleanup": True, "changed": None, "fixed": None, "regression": None}
        for name, body in stage.post.items():
            if name in names:
                starts = names[name]
            elif build is None:
                starts = None
            else:
                starts = {"success": build == "SUCCESS", "failure": build == "FAILURE", "unstable": build == "UNSTABLE",
                          "unsuccessful": build != "SUCCESS"}.get(name, False)  # fmt: skip
            if starts is False:
                continue
            if run.fired and error and stage.unit:
                run.ignored[stage.unit.id] = Loss("condition", "graph", stage.line, f"`post {{ {name} }}` also runs after "
                                                  "a failure.", stage.unit.id)  # fmt: skip
            sure, run.certain = run.certain, both(run.certain, starts)
            self.body(body, run)
            run.certain = sure

    def body(self, nodes: list[Node], run: Run) -> bool | None:
        """True when an exception leaves this block."""
        raised: bool | None = False
        sure = run.certain
        for node in nodes:
            got = self.node(node, run)
            if got is True:
                run.certain = sure
                return True if raised is False else None
            if got is None:
                raised = None
                run.certain = None
        run.certain = sure
        return raised

    def worsen(self, result: str) -> None:
        if self.scope.build is not None and WORSE.get(result, 0) > WORSE[self.scope.build]:
            self.scope.build = result

    def node(self, node: Node, run: Run) -> bool | None:
        scope, kind = self.scope, node.kind
        if kind == "sh":
            fired = run.fired
            status = run_step(node.step, run)
            if node.target is not None:  # returnStatus: true never throws
                scope.names[node.target] = UNKNOWN if status is None else status
                if status != 0 and run.fired and not fired:
                    run.lose("return_status", "shell", node.line, "returnStatus: true hands the exit code to the "
                             "Jenkinsfile, and nothing there stops the build.")  # fmt: skip
                return False
            return None if status is None else status == 1
        if kind == "call":
            before = run.fired
            status = run_step(node.step, run)
            if node.target:
                hit = run.fired and not before
                scope.names[f"{node.target}.status"] = "ERROR" if hit else "OK"
                return False
            return None if status is None else status == 1
        if kind == "junit":
            if run.fired and run.probe.gate == "tests":
                self.worsen("UNSTABLE")
            return False
        if kind == "unstable":
            self.worsen("UNSTABLE")
            return False
        if kind == "raise":
            return True
        if kind == "result":
            if run.fired and node.result != "SUCCESS":
                scope.build = None
                run.doubt(node.line, "The script sets the build result by hand. What Jenkins does next is not judged.")
                return None
            return False
        if kind == "block":
            return self.body(node.children, run)
        if kind in ("catch", "try"):
            raised = self.body(node.children, run)
            if raised is False:
                return self.body(node.end, run)
            sure = run.certain
            run.certain = both(sure, raised)
            again = self.body(node.other, run)
            run.certain = sure
            if again is False:
                if kind == "catch":
                    self.worsen(node.result)
                if raised and run.fired:
                    shown = f"It marks the build {node.result.lower()}, but the" if kind == "catch" else "The"
                    run.lose("catch", "job", node.line, f"`{node.cond}` swallows the failure. {shown} next stage still "
                             "starts.")  # fmt: skip
            self.body(node.end, run)
            return False if again is False else both(raised, again)
        if kind == "if":
            holds = scope.ask(node.cond)
            if holds is not None:
                return self.body(node.children if holds else node.other, run)
            sure = run.certain
            run.certain = both(sure, None)
            ends = [self.body(node.children, run), self.body(node.other, run)]
            run.certain = sure
            if True not in ends and None not in ends:
                return False
            named = any(re.search(rf"\b{re.escape(n)}\b", node.cond) for n in [*scope.names, *run.taint])
            if run.fired and named:
                run.doubt(node.line, "This condition reads the result and may stop the build itself.")
                return None
            return False
        raise AssertionError(kind)

    def when(self, statements: list[Statement], run: Run) -> bool | None:
        value: bool | None = True
        for statement in statements:
            value = both(value, self.asks(statement, run))
        return value

    def asks(self, statement: Statement, run: Run) -> bool | None:
        name, route = statement.name, self.scope.route
        plain, named = groovy.arguments(statement)
        inner = statement.bodies[0].statements if statement.bodies else []
        if name == "not":
            return negate(self.when(inner, run))
        if name == "allOf":
            return self.when(inner, run)
        if name == "anyOf":
            value: bool | None = False
            for one in inner:
                value = either(value, self.asks(one, run))
            return value
        if name == "expression":
            return self.scope.ask(inner[-1].head) if len(inner) == 1 and not inner[0].bodies else None
        if name in ("branch", "tag"):
            pattern = str(named.get("pattern", plain[0] if plain else ""))
            if (name == "tag") != (route.event == "tag"):
                return False
            if named.get("comparator") == "REGEXP":
                return expr.pattern_match(route.ref, f"^(?:{pattern})$")
            return expr.glob(route.ref, pattern, False)
        if name == "buildingTag":
            return route.event == "tag"
        if name == "changeRequest":
            return False
        if name == "environment":
            return self.scope.equal(self.scope.name(f"env.{named.get('name')}"), named.get("value"))
        if name == "equals":
            sides = []
            for key in ("expected", "actual"):
                source = named.get(key)
                sides.append(str(source) if isinstance(source, Text) else source if isinstance(source, bool) else
                             self.scope.name(str(source)))  # fmt: skip
            return self.scope.equal(*sides)
        if name in ("beforeAgent", "beforeInput", "beforeOptions"):
            return True
        return None


class Jenkins(Pipeline):
    system, label = "jenkins", "Jenkins"

    def __init__(self, text, known, doc=None):
        super().__init__(text, known)
        top = groovy.parse(text)
        found = next((s for s in top if s.name == "pipeline" and s.bodies), None)
        if not found:
            raise ReadError("This is a scripted Jenkinsfile. The tool reads declarative ones, which start with `pipeline {`.")
        self.unread = [Unread(s.line, "The Jenkinsfile loads a shared library.", True) for s in top if "@Library" in s.head]
        parts = {s.name: s for s in found.bodies[0].statements if s.bodies}
        if "stages" not in parts:
            raise ReadError("The pipeline has no `stages` block.", found.line)
        self.params, self.choices = {}, {}
        for item in _inner(parts.get("parameters")):
            self.parameter(item)
        self.environment = {}
        for item in _inner(parts.get("environment")):
            pair = re.match(r"(\w+)\s*=\s*(.*)", item.head, re.S)
            value = groovy.value(pair.group(2), item.line) if pair else None
            if isinstance(value, Text) and "$" not in value:
                self.environment[pair.group(1)] = str(value)
        self.stops_unstable = any(s.name == "skipStagesAfterUnstable" for s in _inner(parts.get("options")))
        self.units: list[Unit] = []
        self.stages = self.stage_list(parts["stages"], "", [])
        self.post = None
        if "post" in parts:
            unit = Unit("post", parts["post"].line, "post", [u.id for u in self.units])
            self.post = Stage("post", parts["post"].line, unit=unit)
            self.units.append(unit)
            self.read_post(parts["post"], self.post)
        self.whole = JenkinsGraph(self.units, "jenkins", known, self.unread)
        self.whole.pipeline = self

    def parameter(self, item: Statement) -> None:
        _, named = groovy.arguments(item)
        name = str(named.get("name", ""))
        if item.name == "booleanParam":
            self.params[name] = named.get("defaultValue") is True
            self.choices[name] = [not self.params[name]]
        elif item.name == "choice":
            source = named.get("choices", "")
            options = str(source).replace("\\n", "\n").split("\n") if isinstance(source, Text) else [
                a or b for a, b in re.findall(r"'([^']*)'|\"([^\"]*)\"", str(source))]  # fmt: skip
            self.params[name] = options[0] if options else ""
            self.choices[name] = options[1:5]
        elif name:
            self.params[name] = str(named.get("defaultValue", ""))

    def stage_list(self, block: Statement, prefix: str, before: list[str]) -> list[Stage]:
        found, so_far = [], list(before)
        for item in _inner(block):
            if item.name != "stage" or not item.bodies:
                raise ReadError(f"Expected a stage, found `{item.head[:40]}`.", item.line)
            stage, ids = self.stage(item, prefix, so_far)
            found.append(stage)
            if block.name != "parallel":
                so_far += ids
        return found

    def stage(self, item: Statement, prefix: str, before: list[str]) -> tuple[Stage, list[str]]:
        plain, _ = groovy.arguments(item)
        name = str(plain[0]) if plain else "stage"
        stage = Stage(name, item.line)
        parts = {s.name: s for s in _inner(item) if s.bodies}
        path = f"{prefix}{name}"
        while path in {u.id for u in self.units}:
            path += "'"
        if "when" in parts:
            stage.when, stage.when_line = parts["when"].bodies[0].statements, parts["when"].line
        if "matrix" in parts:
            self.unread.append(Unread(parts["matrix"].line, "A matrix of stages is not followed.", True))
        first = len(self.units)
        for key in ("stages", "parallel"):
            if key in parts:
                stage.children = self.stage_list(parts[key], f"{path} / ", before)
                stage.parallel = key == "parallel"
        ids = [u.id for u in self.units[first:]]
        unit = Unit(path, item.line, name, [*before, *ids], stage=name)
        unit.extra = {"when": (parts["when"].line, parts["when"].bodies[0].end) if "when" in parts else None}
        stage.unit = unit
        if "input" in parts:
            stage.body.append(self.call(unit, parts["input"], "input"))
        if "steps" in parts:
            stage.body += self.nodes(parts["steps"].bodies[0], unit)
        self.units.append(unit)
        if "post" in parts:
            self.read_post(parts["post"], stage)
        return stage, [*ids, unit.id]

    def read_post(self, block: Statement, stage: Stage) -> None:
        for item in _inner(block):
            if item.bodies:
                stage.post[item.name] = self.nodes(item.bodies[0], stage.unit)

    @staticmethod
    def call(unit: Unit, item: Statement, name: str) -> Node:
        _, named = groovy.arguments(item)
        step = Step(item.line, name, call=Atom(item.line, item.head, call=name, inputs=named))
        unit.steps.append(step)
        return Node("call", item.line, step)

    def nodes(self, body: Body, unit: Unit) -> list[Node]:
        return [n for item in body.statements for n in self.read(item, unit)]

    def read(self, item: Statement, unit: Unit) -> list[Node]:
        name, line = item.name, item.line
        plain, named = groovy.arguments(item)
        if name in ("sh", "bat", "powershell", "pwsh"):
            source = named.get("script", plain[0] if plain else "")
            if not isinstance(source, Text):
                self.unread.append(Unread(line, f"The script `{str(source)[:40]}` is put together elsewhere."))
                return []
            step = Step(line, name, script=script_of(source, line, name != "sh"), mode=_mode(source), script_line=line)
            unit.steps.append(step)
            node = Node("sh", line, step)
            if named.get("returnStatus") is True:
                node.target = item.target or f"line {line}"
            return [node]
        if name == "if":
            return [self.read_if(item, 0, unit)]
        if name == "try":
            node = Node("try", line, children=self.nodes(item.bodies[0], unit), cond="try")
            caught = False
            for text, body in zip(item.texts[1:], item.bodies[1:], strict=False):
                if text.strip().startswith("catch"):
                    caught = True
                    node.other += self.nodes(body, unit)
                else:
                    node.end += self.nodes(body, unit)
            if not caught:
                node.other = [Node("raise", line)]
            return [node]
        if name in ("catchError", "warnError"):
            default = "FAILURE" if name == "catchError" else "UNSTABLE"
            result = str(named.get("buildResult", default))
            return [Node("catch", line, children=self.nodes(item.bodies[0], unit), result=result, cond=name)] if item.bodies else []
        if name in ("junit", "xunit", "testNG", "nunit"):
            return [Node("junit", line)]
        if name in ("error", "throw"):
            return [Node("raise", line)]
        if name == "unstable":
            return [Node("unstable", line)]
        if re.match(r"currentBuild\.(?:result|currentResult)\s*=", item.head):
            return [Node("result", line, result=re.sub(r".*=\s*['\"]?(\w+).*", r"\1", item.head, flags=re.S))]
        if name in ("input", "waitForQualityGate"):
            node = self.call(unit, item, name)
            if name == "waitForQualityGate" and item.target:
                node.target = item.target
                node.step.call.inputs = {**node.step.call.inputs, "kept as": item.target}
            return [node]
        if item.bodies:
            if name not in TRANSPARENT and not name.endswith(".inside"):
                self.unread.append(Unread(line, f"`{name or item.head[:40]}` is not a built-in step. Its block is read as if it "
                                                "only wrapped the steps in it."))  # fmt: skip
            return [Node("block", line, children=[n for b in item.bodies for n in self.nodes(b, unit)])]
        if name in QUIET or not name or item.target or "=" in item.head.split("(")[0]:
            return []
        self.unread.append(Unread(line, f"`{name}` comes from a shared library or a plugin the tool does not know.", True))
        return [self.call(unit, item, name)]

    def read_if(self, item: Statement, index: int, unit: Unit) -> Node:
        text = item.texts[index]
        cond = re.search(r"if\s*\((.*)\)\s*$", text.strip(), re.S)
        node = Node("if", item.line, children=self.nodes(item.bodies[index], unit), cond=cond.group(1) if cond else "")
        if index + 1 < len(item.bodies):
            if re.search(r"else\s+if\b", item.texts[index + 1]):
                node.other = [self.read_if(item, index + 1, unit)]
            else:
                node.other = self.nodes(item.bodies[index + 1], unit)
        elif not item.bodies:
            raise ReadError("An `if` without { } is not read.", item.line)
        return node

    def routes(self):
        wanted = re.findall(r"branch\s*(?:\(\s*)?(?:pattern:\s*)?['\"]([^'\"]+)['\"]", self.text)
        wanted += [a or b for a, b in re.findall(r"BRANCH_NAME\s*[!=]=\s*(?:'([^']+)'|\"([^\"]+)\")", self.text)]
        names = branches(self.text, [w for w in wanted if re.fullmatch(r"[\w./*-]+", w)])
        found = [Route(f"push to {n}", "push", n) for n in names]
        if re.search(r"buildingTag|TAG_NAME|\btag\b", self.text):
            found.append(Route("tag v1.0.0", "tag", "v1.0.0"))
        for name, options in self.choices.items():
            for value in options:
                shown = str(value).lower() if isinstance(value, bool) else value
                found.append(Route(f"manual run, {name} = {shown}", "manual", names[0], ((name, value),)))
        return found

    def build(self, route):
        return self.whole


def _inner(statement: Statement | None) -> list[Statement]:
    return statement.bodies[0].statements if statement and statement.bodies else []


def _mode(source: str) -> Mode:
    first = source.split("\n", 1)[0]
    if not first.startswith("#!"):
        return ERREXIT
    return Mode(bool(re.search(r"\s-\w*e", first)), "pipefail" in first,
                f"The script starts with `{first.strip()}`, so Jenkins does not add its own -e")  # fmt: skip
