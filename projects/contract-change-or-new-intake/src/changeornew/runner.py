"""Carries out the flow file, action by action. It holds no business rule: those are in the list."""

from .expressions import Evaluator, ExpressionError, Unsupported

DONE, FAILED, SKIPPED, TIMED_OUT = "Succeeded", "Failed", "Skipped", "TimedOut"


class Waiting(Exception):
    """The run stands at an approval that nobody has answered."""


class Stop(Exception):
    def __init__(self, status, message):
        super().__init__(message)
        self.status, self.message = status, message


class Dropped(Exception):
    """An outside call that did not answer."""


class Run:
    def __init__(self, flow, world, trigger_body):
        self.flow, self.world, self.trigger = flow, world, trigger_body
        self.outputs, self.status, self.children, self.items = {}, {}, {}, []
        self.evaluate = Evaluator({
            "triggerBody": lambda: self.trigger,
            "outputs": lambda name: self._output(name),
            "body": lambda name: self._body(name),
            "item": lambda: self.items[-1],
            "parameters": self._parameter,
            "result": self._result,
        })

    def _result(self, scope):
        return [{"name": child, "status": self.status.get(child, SKIPPED)} for child in self.children[scope]]

    def _parameter(self, name):
        declared = self.flow["definition"]["parameters"] if "definition" in self.flow else self.flow["parameters"]
        if name not in declared:
            raise Unsupported(f"The file uses a parameter it does not declare: {name}")
        return self.world.parameters.get(name, declared[name].get("defaultValue"))

    def _output(self, name):
        return self.outputs.get(name)

    def _body(self, name):
        output = self.outputs.get(name)
        return output.get("body") if isinstance(output, dict) else None

    def start(self):
        """Runs the file to its end, to a Terminate or to an unanswered approval."""
        try:
            status = self._block(self.flow["actions"])
        except Stop as stop:
            return {"status": stop.status, "message": stop.message}
        except Waiting:
            return {"status": "Waiting", "message": "Waiting for the person in Legal to confirm."}
        return {"status": status, "message": ""}

    def _block(self, actions):
        left = dict(actions)
        while left:
            ready = [n for n, a in left.items() if all(before not in left for before in a.get("runAfter", {}))]
            if not ready:
                raise Unsupported("The run-after settings go in a circle.")
            name = ready[0]
            action = left.pop(name)
            wanted = action.get("runAfter", {})
            if any(self.status.get(before) not in statuses for before, statuses in wanted.items()):
                self.status[name] = SKIPPED
                continue
            self.status[name] = self._action(name, action)
        # As in a flow: a failure counts unless a later step was set to run after it.
        handled = {before for action in actions.values() for before, wanted in action.get("runAfter", {}).items()
                   if FAILED in wanted or TIMED_OUT in wanted}
        unhandled = [n for n in actions if self.status[n] in (FAILED, TIMED_OUT) and n not in handled]
        return FAILED if unhandled else DONE

    def _action(self, name, action):
        kind, value = action["type"], self.evaluate.value
        try:
            if kind == "Compose":
                self.outputs[name] = value(action["inputs"])
            elif kind == "Query":
                source = value(action["inputs"]["from"]) or []
                self.outputs[name] = {"body": [x for x in source if self._with(x, action["inputs"]["where"])]}
            elif kind == "Select":
                source = value(action["inputs"]["from"]) or []
                self.outputs[name] = {"body": [self._with(x, action["inputs"]["select"]) for x in source]}
            elif kind == "ParseJson":
                content = value(action["inputs"]["content"])
                check_schema(content, action["inputs"]["schema"], name)
                self.outputs[name] = {"body": content}
            elif kind == "Http":
                self.outputs[name] = {"body": self.world.http(value(action["inputs"]))}
            elif kind == "OpenApiConnection":
                inputs = value(action["inputs"])
                self.outputs[name] = {"body": self.world.connector(inputs["host"]["operationId"], inputs["parameters"])}
            elif kind == "OpenApiConnectionWebhook":
                outcome = self.world.approval(value(action["inputs"])["parameters"])
                if outcome is None:
                    raise Waiting()
                self.outputs[name] = {"body": {"outcome": outcome}}
            elif kind == "If":
                other = action.get("else", {}).get("actions", {})
                branch = action["actions"] if self._test(action["expression"]) else other
                return self._block(branch)
            elif kind == "Scope":
                self.children[name] = list(action["actions"])
                return self._block(action["actions"])
            elif kind == "Terminate":
                inputs = action["inputs"]
                raise Stop(inputs["runStatus"], inputs.get("runError", {}).get("message", ""))
            else:
                raise Unsupported(f"This runner does not know the action type '{kind}' ({name}).")
        except Dropped:
            return TIMED_OUT
        except (ExpressionError, SchemaError):
            return FAILED
        return DONE

    def _with(self, item, expression):
        self.items.append(item)
        try:
            return self.evaluate.value(expression)
        finally:
            self.items.pop()

    def _test(self, expression):
        """The object form of an If condition, as Power Automate writes it."""
        ((operator, arguments),) = expression.items()
        if operator == "and":
            return all([self._test(one) for one in arguments])
        if operator == "or":
            return any([self._test(one) for one in arguments])
        if operator == "not":
            return not self._test(arguments)
        return self.evaluate._call(operator, self.evaluate.value(arguments))


class SchemaError(Exception):
    pass


def check_schema(value, schema, where):
    """The keywords the file's schema uses, and no others."""
    known = {"type", "properties", "required", "items", "enum", "additionalProperties"}
    if set(schema) - known:
        raise Unsupported(f"This runner does not know these schema keywords: {sorted(set(schema) - known)}")
    types = {"object": dict, "array": list, "string": str, "boolean": bool}
    if "type" in schema and not isinstance(value, types[schema["type"]]):
        raise SchemaError(f"{where}: expected {schema['type']}")
    if "enum" in schema and value not in schema["enum"]:
        raise SchemaError(f"{where}: {value!r} is not one of the choices")
    if schema.get("type") == "object":
        if any(key not in value for key in schema.get("required", [])):
            raise SchemaError(f"{where}: a required key is missing")
        if schema.get("additionalProperties") is False and set(value) - set(schema.get("properties", {})):
            raise SchemaError(f"{where}: a key that is not allowed")
        for key, one in schema.get("properties", {}).items():
            if key in value:
                check_schema(value[key], one, f"{where}.{key}")
    if schema.get("type") == "array" and "items" in schema:
        for one in value:
            check_schema(one, schema["items"], where)
