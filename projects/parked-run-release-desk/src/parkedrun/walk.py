"""Follows one agent run through its workflow definition (Amazon States Language), against one world."""

import copy
import json
import re
import time
from collections import Counter
from dataclasses import dataclass, field

from jsonschema import Draft202012Validator, SchemaError
from jsonschema.validators import extend
from referencing import Registry

from .plan import UNREADABLE, BadInput, World, allows, function_name

MAX_VISITS = 2  # an agent loop is followed twice round, then taken as covered
MAX_ITEMS = 100  # of one Map state


class Unknown:
    """A value that nobody can know before the run gets there."""

    def __deepcopy__(self, memo):
        return self

    def __repr__(self):
        return "?"


UNKNOWN = Unknown()


class LaterText(str):
    """A text that Step Functions itself fills in, such as the task token. Its content is not known, its type is."""


LATER = LaterText("(not known yet)")
CONTEXT_TEXTS = ("Token", "Id", "Name", "StartTime", "EnteredTime", "RoleArn")


class Missing(Exception):
    def __init__(self, path):
        self.path = path


class Budget:
    """One check may use this much time, because all visitors share one small machine."""

    def __init__(self, seconds):
        self.end = time.monotonic() + seconds

    def spend(self):
        if time.monotonic() > self.end:
            raise BadInput("This release is too large for the shared demo. Check fewer runs, or use the command line")


@dataclass
class Definition:
    name: str
    states: dict
    start: str
    limit: int | None
    role: str
    rename: dict[str, str] = field(default_factory=dict)  # function -> alias or second function for new runs


@dataclass
class Failure:
    kind: str  # payload, shape, gone, denied, stopped
    target: str
    state: str
    message: str
    route: tuple[str, ...] = ()
    caught_by: str = ""
    sent: object = None
    needs: object = None

    @property
    def key(self):
        return f"{self.kind}:{self.target}"


@dataclass
class Walk:
    failures: list[Failure] = field(default_factory=list)
    unjudged: list[str] = field(default_factory=list)
    clean_end: bool = False
    failed_end: bool = False
    waits: dict[str, object] = field(default_factory=dict)  # where a run can park, with its data there
    calls: list[dict] = field(default_factory=list)


def parse_definition(text, name, role):
    if text == UNREADABLE:
        return "the plan does not show this definition: it is unknown until apply"
    try:
        found = json.loads(text) if isinstance(text, str) else text
        limit = found.get("TimeoutSeconds")
        if found.get("QueryLanguage", "JSONPath") != "JSONPath":
            return "it is written in JSONata, which this desk does not read"
        if not isinstance(found["States"], dict) or found["StartAt"] not in found["States"]:
            raise KeyError("StartAt")
        for state in found["States"].values():
            state["Type"]  # noqa: B018
        return Definition(name, found["States"], found["StartAt"], limit if isinstance(limit, int) else None, role)
    except (KeyError, TypeError, ValueError, AttributeError) as error:
        raise BadInput(f"the definition of {name} is not a readable state machine ({error})") from error


# --- JSONPath, the part that Step Functions workflows use to pass data on

TOKEN = re.compile(r"\.([A-Za-z_][\w-]*)|\[(\d+)\]|\['([^']+)'\]")


def tokens(path):
    """The steps of a plain path, or None for one that filters or searches."""
    found, at = [], 1
    while at < len(path):
        match = TOKEN.match(path, at)
        if not match:
            return None
        name, index, quoted = match.groups()
        found.append(int(index) if index is not None else name or quoted)
        at = match.end()
    return tuple(found)


def lookup(data, path):
    if path.startswith("$$"):
        return LATER if path.rsplit(".", 1)[-1] in CONTEXT_TEXTS and ".Input" not in path else UNKNOWN
    steps = tokens(path)
    if steps is None:
        return UNKNOWN
    for step in steps:
        if data is UNKNOWN:
            return UNKNOWN
        if isinstance(step, int):
            if not isinstance(data, list) or step >= len(data):
                raise Missing(path)
        elif not isinstance(data, dict) or step not in data:
            raise Missing(path)
        data = data[step]
    return data


def fill(template, data):
    if isinstance(template, dict):
        result = {}
        for key, value in template.items():
            if key.endswith(".$") and isinstance(value, str):
                result[key[:-2]] = lookup(data, value) if value.startswith("$") else UNKNOWN
            else:
                result[key] = fill(value, data)
        return result
    if isinstance(template, list):
        return [fill(item, data) for item in template]
    return template


def put(data, path, value):
    steps = tokens(path)
    if not steps:
        return value
    if data is UNKNOWN or any(isinstance(s, int) for s in steps):
        return UNKNOWN
    root = dict(data) if isinstance(data, dict) else {}
    node = root
    for step in steps[:-1]:
        node[step] = dict(node[step]) if isinstance(node.get(step), dict) else {}
        node = node[step]
    node[steps[-1]] = value
    return root


# --- contracts


def _count_ref(validator, ref, instance, schema):
    validator.format_checker.spend()
    yield from Draft202012Validator.VALIDATORS["$ref"](validator, ref, instance, schema)


# `pattern` is skipped: a hostile expression could hold the shared process for minutes.
UNTESTED = ("pattern", "format")
Contract = extend(Draft202012Validator, {**dict.fromkeys(UNTESTED), "$ref": _count_ref})
UNREADABLE_KEYWORDS = {"patternProperties", "$dynamicRef"}


def _keywords(schema):
    if isinstance(schema, list):
        for item in schema:
            yield from _keywords(item)
    if isinstance(schema, dict):
        for key, value in schema.items():
            yield key, value
            named = key in ("properties", "$defs", "definitions", "dependentSchemas") and isinstance(value, dict)
            if key not in ("const", "enum", "default", "examples"):
                yield from _keywords(list(value.values()) if named else value)


def untested(schema):
    return {(key, str(value)) for key, value in _keywords(schema) if key in UNTESTED}


def holds_unknown(value):
    if isinstance(value, dict):
        return any(holds_unknown(v) for v in value.values())
    if isinstance(value, list):
        return any(holds_unknown(v) for v in value)
    return value is UNKNOWN or isinstance(value, LaterText)


def is_real(error):
    """An error that stands whatever the unknown values turn out to be."""
    if error.context:
        branches = {}
        for inner in error.context:
            branches[inner.schema_path[0]] = branches.get(inner.schema_path[0], False) or is_real(inner)
        return all(branches.values())
    if error.instance is UNKNOWN:
        return False
    if isinstance(error.instance, LaterText):
        return error.validator == "type"
    return error.validator in ("required", "type", "additionalProperties") or not holds_unknown(error.instance)


def schema_problem(schema, payload, budget):
    """(what is wrong whatever happens, whether it could also be wrong for a value nobody knows yet)"""
    doubt = False
    try:
        found = Contract(schema, registry=Registry(), format_checker=budget).iter_errors(payload)
        for error in found:
            if is_real(error):
                return error.message, False
            doubt = True
    except RecursionError as error:
        raise BadInput("contracts: a schema refers to itself without end") from error
    except Exception as error:
        if isinstance(error, BadInput):
            raise
        raise BadInput(f"contracts: a schema cannot be used ({type(error).__name__})") from error
    return None, doubt


def check_contracts(contracts):
    if not isinstance(contracts, dict) or not isinstance(contracts.get("code"), dict):
        raise BadInput('contracts: expected {"code": {"name:tag": {"accepts": ..., "returns": ...}}}')
    for part in ("callbacks", "starts"):
        if not isinstance(contracts.get(part, {}), dict):
            raise BadInput(f"contracts: {part} must be an object")
    for name, entry in contracts["code"].items():
        if not isinstance(entry, dict) or not isinstance(entry.get("accepts", True), dict | bool):
            raise BadInput(f"contracts: {name} needs a JSON schema under accepts")
        try:
            Draft202012Validator.check_schema(entry.get("accepts", True))
            refused = UNREADABLE_KEYWORDS & {key for key, _ in _keywords(entry.get("accepts", True))}
            if refused:
                raise BadInput(f"contracts: the schema of {name} uses {refused.pop()}, which this desk does not read")
        except SchemaError as error:
            raise BadInput(f"contracts: the schema of {name} is not valid ({error.message[:120]})") from error
        except RecursionError as error:
            raise BadInput(f"contracts: the schema of {name} is nested too deep") from error


# --- choices

COMPARE = {
    "Equals": lambda a, b: a == b,
    "LessThan": lambda a, b: a < b,
    "GreaterThan": lambda a, b: a > b,
    "LessThanEquals": lambda a, b: a <= b,
    "GreaterThanEquals": lambda a, b: a >= b,
}
KINDS = {"String": str, "Numeric": int | float, "Boolean": bool}


def decide(rule, data, guessed):
    """True, False, or None for maybe. Raises Missing where the real service would stop the run."""
    if "And" in rule:
        result = True
        for part in rule["And"]:
            try:
                got = decide(part, data, guessed)
            except Missing:
                if result is None:
                    return None  # an earlier part, such as IsPresent, may have guarded it
                raise
            if got is False:
                return False
            result = None if got is None else result
        return result
    if "Or" in rule:
        result = False
        for part in rule["Or"]:
            got = decide(part, data, guessed)
            if got is True:
                return True
            result = None if got is None else result
        return result
    if "Not" in rule:
        got = decide(rule["Not"], data, guessed)
        return None if got is None else not got
    path = rule["Variable"]
    open_question = is_guessed(path, guessed)
    if "IsPresent" in rule:
        try:
            present = lookup(data, path) is not UNKNOWN or None
        except Missing:
            present = False
        return None if open_question or present is None else present == rule["IsPresent"]
    value = lookup(data, path)
    if value is UNKNOWN or open_question:
        return None
    for kind, types in KINDS.items():
        for name, test in COMPARE.items():
            if kind + name in rule:
                wrong = not isinstance(value, types) or (kind == "Numeric" and isinstance(value, bool))
                return False if wrong else test(value, rule[kind + name])
    if "IsNull" in rule:
        return (value is None) == rule["IsNull"]
    return None


def is_guessed(path, guessed):
    steps = tokens(path) if not path.startswith("$$") else None
    return steps is None or any(steps[: len(g)] == g or g[: len(steps)] == steps for g in guessed)


def _called(resource, parameters):
    name = resource.split(":states:::")[-1]
    chosen_late = {"FunctionName.$", "QueueUrl.$", "TableName.$"} & set(parameters or {})
    return f"{name} with a target chosen while it runs" if chosen_late else name


# --- the walk


@dataclass
class Step:
    name: str
    data: object
    route: tuple[str, ...]
    visits: Counter
    guessed: frozenset
    writers: tuple  # (path steps, function) of every value a function wrote
    changed: bool  # a function with new code has already run on this route
    called: bool = False  # the run is parked here: the call itself is already made
    failed: bool = False


class Walker:
    def __init__(self, definition, world: World, base: World, contracts, budget, strict=False):
        self.definition, self.world, self.base = definition, world, base
        self.contracts, self.budget, self.strict = contracts, budget, strict
        self.walk = Walk()

    def run(self, name, data, called=False, known=True):
        self._states(self.definition.states, name, data, called, frozenset() if known else frozenset({()}), (), 0)
        return self.walk

    def _states(self, states, name, data, called, guessed, route, depth):
        """Walks every route from here. Returns what the first finished route hands on."""
        if depth > 5:
            raise BadInput(f"{self.definition.name}: Parallel and Map states are nested too deep")
        final = UNKNOWN
        stack = [Step(name, data, route, Counter(), guessed, (), False, called)]
        while stack:
            self.budget.spend()
            step = stack.pop()
            if step.visits[step.name] >= MAX_VISITS:
                continue
            state = states.get(step.name)
            if not isinstance(state, dict) or "Type" not in state:
                raise BadInput(f"{self.definition.name}: there is no state called {step.name!r}")
            step.visits = step.visits + Counter([step.name])
            step.route = (*step.route, step.name)
            try:
                following = self._one(state, step, depth)
            except Missing as missing:
                writer = self._writer(step, missing.path)
                said = f"{missing.path} is not there"
                if writer and self._code(writer) != self._code(writer, self.base):
                    said = f"{missing.path} is not in what the new {writer.split(':')[0]} returns"
                kind_target = writer.split(":")[0] if writer else f"{self.definition.name}/{step.name}"
                self.walk.failures.append(Failure("shape", kind_target, step.name, said, step.route))
                self.walk.failed_end = True
                continue
            except (KeyError, TypeError, AttributeError) as error:
                raise BadInput(f"{self.definition.name}: state {step.name} cannot be read ({error})") from error
            if following is None:
                if step.failed:
                    self.walk.failed_end = True
                elif depth == 0:
                    self.walk.clean_end = True
                final = step.data if final is UNKNOWN else final
            else:
                stack.extend(reversed(following))
        return final

    def _writer(self, step, path):
        steps = tokens(path) or ()
        for wrote, function in reversed(step.writers):
            if steps[: len(wrote)] == wrote:
                return function
        return ""

    def _code(self, ref, world=None):
        name, _, qualifier = ref.partition(":")
        return self._resolve(world or self.world, name, qualifier)[1]

    def _one(self, state, step, depth):
        kind = state["Type"]
        if kind in ("Succeed", "Fail"):
            return None
        if kind == "Choice":
            return self._choice(state, step)
        if kind == "Wait":
            if not step.called:
                self.walk.waits.setdefault(step.name, step.data)
                if "TimestampPath" in state:
                    lookup(step.data, state["TimestampPath"])
            return self._next(state, step, step.data)
        raw = step.data
        given = lookup(raw, state["InputPath"]) if state.get("InputPath") else {} if "InputPath" in state else raw
        if kind == "Pass":
            sent = fill(state["Parameters"], given) if "Parameters" in state else given
            return self._finish(state, step, raw, copy.deepcopy(state.get("Result", sent)), "")
        if kind == "Task":
            return self._task(state, step, raw, given)
        if kind == "Parallel":
            sent = fill(state["Parameters"], given) if "Parameters" in state else given
            result = [
                self._states(b["States"], b["StartAt"], sent, False, step.guessed, step.route, depth + 1)
                for b in state["Branches"]
            ]
            return self._finish(state, step, raw, result, "")
        if kind == "Map":
            inner = state.get("ItemProcessor") or state["Iterator"]
            items = UNKNOWN if "ItemReader" in state else lookup(given, state.get("ItemsPath", "$"))
            template = state.get("ItemSelector", state.get("Parameters"))
            result = []
            if isinstance(items, list) and len(items) > MAX_ITEMS:
                self._note(f"{step.name}: only the first {MAX_ITEMS} of {len(items)} items were followed")
            for item in items[:MAX_ITEMS] if isinstance(items, list) else [UNKNOWN]:
                data = fill(template, given) if template is not None else item
                result.append(
                    self._states(
                        inner["States"], inner["StartAt"], data, False, step.guessed | {()}, step.route, depth + 1
                    )
                )
            return self._finish(state, step, raw, result, "")
        raise BadInput(f"{self.definition.name}: state type {kind!r} is not known")

    def _choice(self, state, step):
        found = []
        for rule in state["Choices"]:
            verdict = decide(rule, step.data, step.guessed)
            if verdict is not False:
                found.append(self._go(step, rule["Next"], step.data))
            if verdict is True:
                return found
        if state.get("Default"):
            found.append(self._go(step, state["Default"], step.data))
        elif not found:
            raise Missing("a matching choice")
        return found

    def _go(self, step, name, data, **more):
        kept = {k: getattr(step, k) for k in ("route", "visits", "guessed", "writers", "changed", "failed")}
        return Step(name, data, **(kept | more))

    def _next(self, state, step, data, **more):
        if state.get("OutputPath"):
            data = lookup(data, state["OutputPath"])
            if state["OutputPath"] != "$":
                more["guessed"] = frozenset({()})
        if state.get("End") or "Next" not in state:
            step.data = data
            return None
        return [self._go(step, state["Next"], data, **more)]

    def _finish(self, state, step, raw, result, writer):
        path = state.get("ResultPath", "$")
        if "ResultSelector" in state:
            result = fill(state["ResultSelector"], result)
        if path is None:
            return self._next(state, step, raw)
        steps = tokens(path) or ()
        return self._next(
            state,
            step,
            put(raw, path, result),
            guessed=step.guessed | {steps},
            writers=(*step.writers, (steps, writer)) if writer else step.writers,
        )

    def _task(self, state, step, raw, given):
        resource = state["Resource"]
        parameters = state.get("Parameters")
        service = re.fullmatch(r"arn:[\w-]+:states:::([\w:-]+?)(\.\w+(?::\d)?)?", resource)
        callback = bool(service and service.group(2) == ".waitForTaskToken")
        sent = given if step.called or parameters is None else fill(parameters, given)
        if callback and not step.called:
            self.walk.waits.setdefault(step.name, raw)

        writer, action, returned, wrapped = "", "", UNKNOWN, False
        failures, followed = [], False
        uses_result = state.get("ResultPath", "$") is not None and "Next" in state
        if ":function:" in resource or (service and service.group(1) == "lambda:invoke"):
            if service:
                wrapped = True
                parameters = parameters or {}
                target = str(parameters.get("FunctionName", ""))
                qualifier = parameters.get("Qualifier")
                payload = sent.get("Payload", {}) if isinstance(sent, dict) else UNKNOWN
            else:
                target, qualifier, payload = resource, None, sent
            if target:
                followed = True
                writer, returned, failures = self._invoke(
                    step, target, qualifier, payload, uses_result and not callback
                )
        elif service and service.group(1).startswith("sqs:sendMessage") and "QueueUrl" in (parameters or {}):
            action = "sqs:SendMessage"
            failures, followed = self._store(step, action, parameters["QueueUrl"], "queues"), True
        elif service and service.group(1).startswith("dynamodb:") and "TableName" in (parameters or {}):
            verb = service.group(1).split(":")[1]
            action = "dynamodb:" + verb[:1].upper() + verb[1:]
            failures, followed = self._store(step, action, parameters["TableName"], "tables"), True
        if not followed and not step.called:
            self._note(f"{step.name}: it calls {_called(resource, parameters)}, which this desk does not follow")
        if callback and self.strict and uses_result and step.name not in self.contracts.get("callbacks", {}):
            self._note(f"{step.name}: the contracts hold no example of the answer it waits for")
        if callback:
            returned, writer = copy.deepcopy(self.contracts.get("callbacks", {}).get(step.name, UNKNOWN)), ""
        elif wrapped:
            returned = {"Payload": returned, "StatusCode": 200}

        extra = []
        if failures and not step.called:
            for failure in failures:
                handler = next(
                    (
                        c
                        for c in state.get("Catch", [])
                        if {"States.ALL", "States.TaskFailed"} & set(c.get("ErrorEquals", []))
                    ),
                    None,
                )
                if handler:
                    failure.caught_by = handler["Next"]
                    data = put(raw, handler.get("ResultPath") or "$", UNKNOWN) if "ResultPath" in handler else UNKNOWN
                    extra = [self._go(step, handler["Next"], data, guessed=frozenset({()}), failed=True)]
                self.walk.failures.append(failure)
            # Go on as if this were repaired, so that a second problem behind it is found now and not next week.
            step.failed = True
        try:
            following = self._finish(state, step, raw, returned, writer)
        except Missing:
            if failures and not step.called:
                self.walk.failed_end = True
                return extra
            raise
        return None if following is None and not extra else (following or []) + extra

    def _resolve(self, world, name, qualifier):
        """(what happened, code) for one name in one world."""
        function = world.functions.get(name)
        if function is None:
            return ("gone", "") if name in self.base.functions or name in self.world.functions else ("outside", "")
        if qualifier in ("", "$LATEST"):
            return "ok", function.latest
        version = function.aliases.get(qualifier, qualifier)
        if version in function.versions:
            return "ok", function.versions[version]
        old = self.base.functions.get(name)
        if qualifier.isdigit():
            return ("gone", "") if function.fresh and old else ("outside", "")
        if qualifier in function.aliases:
            return "outside", ""
        return (
            ("gone", "")
            if (old and qualifier in old.aliases) or function.aliases or function.fresh
            else ("outside", "")
        )

    def _invoke(self, step, target, qualifier, payload, uses_result):
        name = function_name(target)
        if not qualifier:
            match = re.search(r":function:[^:]+:([^:]+)$", target)
            qualifier = match.group(1) if match else target.partition(":")[2] if ":function:" not in target else ""
        name, qualifier = self._renamed(name, qualifier)
        label = name + (f":{qualifier}" if qualifier else "")
        if step.called:
            return label, UNKNOWN, []
        failures = []
        how, code = self._resolve(self.world, name, qualifier)
        _, old_code = self._resolve(self.base, name, qualifier)
        if how == "gone":
            said = f"{label} no longer exists after the apply"
            failures.append(Failure("gone", label, step.name, said, step.route))
        else:
            failures += self._permission(step, "lambda:InvokeFunction", self._arn(name, qualifier, target), label)
        contract = self.contracts["code"].get(code) if code else None
        old_contract = self.contracts["code"].get(old_code) if old_code else None
        changed = how == "ok" and code != old_code
        problem, matters = None, changed or step.changed or self.strict
        if contract is not None:
            problem, doubt = schema_problem(contract.get("accepts", True), payload, self.budget)
            if problem:
                said = f"the {'new ' if changed else ''}{name} refuses the input: {problem}"
                failures.append(
                    Failure("payload", name, step.name, said, step.route, "", payload, contract.get("accepts"))
                )
            elif doubt and matters:
                self._note(f"{step.name}: the input of {name} depends on a value nobody knows yet, so check it by hand")
            rules = set()
            if contract is not old_contract:
                rules = untested(contract.get("accepts")) - untested((old_contract or {}).get("accepts"))
            for word, _ in rules:
                self._note(f"{step.name}: the new contract of {name} sets a {word}, which this desk does not test")
            if uses_result and matters and "returns" not in contract:
                self._note(f"{step.name}: the contract of {code} has no example of what it returns")
        elif how == "ok" and matters:
            self._note(f"{step.name}: no contract for {code or label}, so nobody can say if its input fits")
        elif how == "outside" and self.strict and name in self.world.functions:
            self._note(f"{step.name}: the plan does not say which code {label} runs")
        elif how == "outside" and self.strict:
            self._note(f"{step.name}: {label} is not in this plan, so nobody can say if it exists")
        self.walk.calls.append({"state": step.name, "function": label, "code": code or "?", "was": old_code or "-"})
        step.changed = step.changed or changed
        source = old_contract if how == "gone" or problem else contract
        returned = copy.deepcopy(source["returns"]) if source and "returns" in source else UNKNOWN
        return label, returned, failures

    def _renamed(self, name, qualifier):
        new = self.definition.rename.get(name)
        if new is None:
            return name, qualifier
        return (name, new[1:]) if new.startswith(":") else (new, qualifier)

    def _arn(self, name, qualifier, target):
        known = self.world.functions.get(name) or self.base.functions.get(name)
        arn = known.arn if known else target if target.startswith("arn:") else ""
        arn = re.sub(r"(:function:[^:]+).*", r"\1", arn)
        return arn and arn + (f":{qualifier}" if qualifier else "")

    def _store(self, step, action, target, part):
        if step.called or not isinstance(target, str):
            return []
        now, was = getattr(self.world, part), getattr(self.base, part)
        label = target.rsplit("/", 1)[-1]
        if target in was and target not in now:
            return [Failure("gone", label, step.name, f"{label} no longer exists after the apply", step.route)]
        return self._permission(step, action, now.get(target) or "", label)

    def _permission(self, step, action, arn, label):
        name = self.definition.role
        role, old = self.world.roles.get(name), self.base.roles.get(name)
        same = role and old and (old.statements, old.opaque) == (role.statements, role.opaque)
        if not arn:
            wide = role and allows(role, action, label) and not any(s.get("Effect") == "Deny" for s in role.statements)
            if role != old and not same and not wide:
                self._note(f"{step.name}: role {name} changes, and {label} is not in this plan to check it against")
            return []
        if role is None:
            if name not in self.base.roles:
                return []
            verdict = False
        else:
            verdict = allows(role, action, arn)
        if verdict is None:
            if not same:
                self._note(f"{step.name}: cannot tell if role {name} may call {label} ({role.opaque or 'conditions'})")
            return []
        if verdict:
            return []
        said = f"role {name} may not call {label}"
        return [Failure("denied", f"{name}:{label}", step.name, said, step.route, sent=arn, needs=action)]

    def _note(self, text):
        if text not in self.walk.unjudged:
            self.walk.unjudged.append(text)
