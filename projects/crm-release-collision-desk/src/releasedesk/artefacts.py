"""Reads Salesforce source files, Power Automate definitions and Power BI TMDL into one org model."""

import json
import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from functools import lru_cache

from .formula import Unsupported, fields, literals, parse

NUMBERS = {"Currency", "Number", "Percent", "Double"}
QUIET = {
    "apiVersion", "label", "description", "processType", "status", "interviewLabel", "environments", "processMetadataValues", "fullName",
    "locationX", "locationY", "runInMode", "triggerOrder", "areMetricsLoggedToDataCloud",
}  # fmt: skip
FLOW_PARTS = {"start", "decisions", "assignments", "recordCreates", "recordUpdates", "actionCalls"}
OPERATORS = {
    "EqualTo": "equals", "NotEqualTo": "differs", "GreaterThan": "greater", "GreaterThanOrEqualTo": "greaterorequals", "LessThan": "less",
    "LessThanOrEqualTo": "lessorequals", "Contains": "contains",
}  # fmt: skip


@dataclass(frozen=True)
class Ref:
    """A field an artefact depends on, with the text it is compared with or set to, if there is one."""

    field: str
    literal: str | None
    how: str  # "reads", "compares" or "writes"


@dataclass
class Part:
    kind: str  # field, rule, flow, cloud flow, report
    path: str
    name: str
    body: dict
    refs: list[Ref] = field(default_factory=list)


@dataclass
class Org:
    object: str = ""
    fields: dict[str, dict] = field(default_factory=dict)
    parts: list[Part] = field(default_factory=list)
    problems: list[dict] = field(default_factory=list)

    def of(self, kind: str) -> list[Part]:
        return [p for p in self.parts if p.kind == kind]


def _xml(text: str) -> ET.Element:
    if "<!DOCTYPE" in text or "<!ENTITY" in text:
        raise Unsupported("a DOCTYPE is not accepted")
    try:
        root = ET.fromstring(text.encode())
    except ET.ParseError as e:
        raise Unsupported(f"not valid XML: {e}") from None
    for el in root.iter():
        el.tag = el.tag.rsplit("}", 1)[-1]
    return root


def _get(el: ET.Element, path: str, default: str = "") -> str:
    return (el.findtext(path) or default).strip()


def _value(el: ET.Element | None) -> tuple:
    if el is None or not len(el):
        return ("lit", "")
    child, text = el[0], (el[0].text or "").strip()
    if child.tag == "numberValue":
        return ("lit", float(text))
    if child.tag == "booleanValue":
        return ("lit", text == "true")
    if child.tag == "elementReference":
        if not text.startswith("$Record."):
            raise Unsupported(f"the reference {text} is not supported here")
        return ("field", text.removeprefix("$Record."))
    if child.tag in ("stringValue", "dateValue"):
        return ("lit", text)
    raise Unsupported(f"the value type {child.tag} is not supported here")


def _condition(el: ET.Element, left: str, right: str) -> tuple:
    name, op, value = _get(el, left).removeprefix("$Record."), _get(el, "operator"), _value(el.find(right))
    if op == "IsNull":
        test = ("call", "isnull", [("field", name)])
        return test if value[1] is True else ("call", "not", [test])
    if op == "IsChanged":
        test = ("call", "ischanged", [("field", name)])
        return test if value[1] is True else ("call", "not", [test])
    if op not in OPERATORS:
        raise Unsupported(f"the operator {op} is not supported here")
    return ("call", OPERATORS[op], [("field", name), value])


def _joined(logic: str, tests: list[tuple]) -> tuple:
    if logic.lower() not in ("and", "or", ""):
        raise Unsupported(f"custom condition logic ({logic}) is not supported here")
    return ("call", logic.lower() or "and", tests)


def _refs(tree: tuple) -> list[Ref]:
    compared = [Ref(f, v, "compares") for f, v in literals(tree)]
    return compared + [Ref(f, None, "reads") for f in fields(tree)]


def _write_ref(name: str, value: tuple) -> list[Ref]:
    return [Ref(name, value[1] if value[0] == "lit" and isinstance(value[1], str) else None, "writes")] + _refs(value)


def _flow(root: ET.Element, path: str) -> Part | None:
    if _get(root, "status", "Active") != "Active":
        return None
    unknown = sorted({el.tag for el in root} - QUIET - FLOW_PARTS)
    if unknown:
        raise Unsupported(f"the flow uses {', '.join(unknown)}, which this page does not run")
    start = root.find("start")
    if start is None or _get(start, "triggerType") not in ("RecordBeforeSave", "RecordAfterSave"):
        raise Unsupported("only record-triggered flows are run here")
    if start.find("scheduledPaths") is not None:
        raise Unsupported("scheduled paths are not run here")
    refs: list[Ref] = []
    when = _joined(_get(start, "filterLogic"), [_condition(f, "field", "value") for f in start.findall("filters")])
    refs += _refs(when)
    steps: dict[str, dict] = {}
    for el in root:
        if el.tag not in FLOW_PARTS - {"start"}:
            continue
        step = {"kind": el.tag, "label": _get(el, "label") or _get(el, "name"), "next": _get(el, "connector/targetReference")}
        if el.tag == "decisions":
            step["next"] = _get(el, "defaultConnector/targetReference")
            step["rules"] = [
                (_joined(_get(r, "conditionLogic"), [_condition(c, "leftValueReference", "rightValue") for c in r.findall("conditions")]),
                 _get(r, "connector/targetReference"))
                for r in el.findall("rules")
            ]  # fmt: skip
            refs += [x for test, _ in step["rules"] for x in _refs(test)]
        elif el.tag == "assignments":
            step["set"] = []
            for a in el.findall("assignmentItems"):
                target = _get(a, "assignToReference")
                if not target.startswith("$Record.") or _get(a, "operator") != "Assign":
                    raise Unsupported(f"the assignment to {target or 'nothing'} is not supported here")
                step["set"].append((target.removeprefix("$Record."), _value(a.find("value"))))
        elif el.tag == "recordUpdates":
            if _get(el, "inputReference") != "$Record":
                raise Unsupported("only updates of the record that started the flow are run here")
            step["set"] = [(_get(a, "field"), _value(a.find("value"))) for a in el.findall("inputAssignments")]
        elif el.tag == "recordCreates":
            made = {_get(a, "field"): _value(a.find("value")) for a in el.findall("inputAssignments")}
            step["object"], step["subject"] = _get(el, "object"), made.get("Subject", ("lit", step["label"]))
        else:
            if _get(el, "actionType") != "emailSimple":
                raise Unsupported(f"the action {_get(el, 'actionName') or 'without a name'} is not run here")
            given = {_get(a, "name"): _value(a.find("value")) for a in el.findall("inputParameters")}
            step["subject"] = given.get("emailSubject", ("lit", step["label"]))
        refs += [x for name, v in step.get("set", []) for x in _write_ref(name, v)]
        steps[_get(el, "name")] = step
    body = {
        "object": _get(start, "object"), "before": _get(start, "triggerType") == "RecordBeforeSave", "when": when, "steps": steps,
        "on_update": "Update" in _get(start, "recordTriggerType"), "first": _get(start, "connector/targetReference"),
        "only_when_met": _get(start, "doesRequireRecordChangedToMeetCriteria") == "true",
    }  # fmt: skip
    return Part("flow", path, _get(root, "label") or _stem(path), body, refs)


def _stem(path: str) -> str:
    return path.rsplit("/", 1)[-1].split(".")[0]


def _template(v) -> tuple:
    if isinstance(v, bool) or v is None:
        return ("lit", v)
    if isinstance(v, int | float):
        return ("lit", float(v))
    if not isinstance(v, str):
        raise Unsupported("a list or an object is used as a value")
    if v.startswith("@") and not v.startswith("@{"):
        return parse(v)
    pieces = re.split(r"@\{(.*?)\}", v)
    if len(pieces) == 1:
        return ("lit", v)
    return ("call", "concat", [("lit", p) if i % 2 == 0 else parse(p) for i, p in enumerate(pieces)])


def _object_condition(c, depth=0) -> tuple:
    if depth > 20:
        raise Unsupported("the condition is nested too deeply")
    if isinstance(c, str):
        return _template(c)
    if not isinstance(c, dict) or len(c) != 1:
        raise Unsupported("a condition this page cannot read")
    name, args = next(iter(c.items()))
    if name.lower() in ("and", "or"):
        return ("call", name.lower(), [_object_condition(x, depth + 1) for x in args])
    if name.lower() == "not":
        return ("call", "not", [_object_condition(args, depth + 1)])
    if name.lower() not in ("equals", "greater", "greaterorequals", "less", "lessorequals", "contains") or not isinstance(
        args, list
    ):
        raise Unsupported(f"the condition {name} is not supported here")
    return ("call", name.lower(), [_template(a) for a in args])


def _actions(actions: dict, table: list[str], refs: list[Ref], depth=0) -> list[dict]:
    if depth > 10:
        raise Unsupported("the actions are nested too deeply")
    done, out = set(), []
    while len(done) < len(actions):
        ready = [n for n, a in actions.items() if n not in done and set(a.get("runAfter") or {}) <= done]
        if not ready:
            raise Unsupported("the order of the actions cannot be worked out")
        for name in ready:
            done.add(name)
            a, label = actions[name], name.replace("_", " ")
            if any(states != ["Succeeded"] for states in (a.get("runAfter") or {}).values()):
                raise Unsupported(f"the action {label} runs after a failure, which is not run here")
            if a.get("type") == "If":
                test = _object_condition(a["expression"])
                refs += _refs(test)
                out.append({"kind": "if", "label": label, "test": test, "yes": _actions(a.get("actions") or {}, table, refs, depth + 1),
                            "no": _actions((a.get("else") or {}).get("actions") or {}, table, refs, depth + 1)})  # fmt: skip
                continue
            inputs = a.get("inputs") or {}
            op, params = (inputs.get("host") or {}).get("operationId", ""), inputs.get("parameters") or {}
            if op == "SendEmailV2":
                step = {
                    "kind": "email",
                    "label": label,
                    "to": _template(params.get("emailMessage/To", "")),
                    "subject": _template(params.get("emailMessage/Subject", label)),
                }
                refs += _refs(step["to"]) + _refs(step["subject"])
            elif op == "PatchItem":
                table.append(params.get("table", ""))
                step = {
                    "kind": "write",
                    "label": label,
                    "set": [(k.removeprefix("item/"), _template(v)) for k, v in params.items() if k.startswith("item/")],
                }
                refs += [x for n, v in step["set"] for x in _write_ref(n, v)]
            else:
                raise Unsupported(f"the action {label} ({op or a.get('type', 'no type')}) is not run here")
            out.append(step)
    return out


def _cloud_flow(text: str, path: str) -> Part:
    try:
        doc = json.loads(text)
        props = doc["properties"]
        name, triggers, actions = (
            props.get("displayName") or _stem(path),
            props["definition"]["triggers"],
            props["definition"]["actions"],
        )
        trigger = next(iter(triggers.values()))
    except (ValueError, KeyError, TypeError, AttributeError, StopIteration, RecursionError):
        raise Unsupported("not a Power Automate definition (properties, definition, triggers, actions)") from None
    refs, table = [], []
    op = ((trigger.get("inputs") or {}).get("host") or {}).get("operationId", "")
    if trigger.get("type") == "Request":
        on = "request"
    elif op == "GetOnUpdatedItems":
        on = "modified"
        table.append(((trigger.get("inputs") or {}).get("parameters") or {}).get("table", ""))
    else:
        raise Unsupported(f"the trigger {op or trigger.get('type', 'without a type')} is not run here")
    when = ("call", "and", [parse(c["expression"]) for c in trigger.get("conditions") or []])
    if on == "modified":
        refs += _refs(when)
    try:
        steps = _actions(actions, table, refs)
    except (KeyError, TypeError, AttributeError):
        raise Unsupported("an action without the parts it needs") from None
    # What a request brings along is not a field of the record.
    refs = [r for r in refs if on == "modified" or r.how == "writes"]
    return Part("cloud flow", path, name, {"on": on, "when": when, "steps": steps, "tables": set(table)}, refs)


MEASURE = re.compile(
    r"^CALCULATE\(\s*(?:SUM\(\s*(\w+)\[([^\]]+)\]\s*\)|(COUNTROWS)\(\s*\w+\s*\))\s*,\s*\w+\[([^\]]+)\]\s*(?:IN\s*\{([^}]*)\}|=\s*(\"[^\"]*\"))\s*\)$",
    re.I,
)


def _report(text: str, path: str) -> Part:
    head = re.search(r"^table\s+'?([^'\n]+)'?", text, re.M)
    if not head:
        raise Unsupported("not a Power BI table definition (TMDL)")
    columns, measures, refs = {}, [], []
    for block in re.split(r"\n(?=\t(?:column|measure|partition)\b)", text):
        if m := re.match(r"\tcolumn\s+(?:'([^']+)'|(\S+))", block):
            if s := re.search(r"sourceColumn:\s*(\S+)", block):
                columns[m[1] or m[2]] = s[1]
        elif m := re.match(r"\tmeasure\s+(?:'([^']+)'|(\S+))\s*=\s*([^\n]+)", block):
            measures.append((m[1] or m[2], m[3].strip()))
    selected = [f for m in re.finditer(r"Table\.SelectColumns\([^{]*\{([^}]*)\}", text) for f in re.findall(r'"([^"]+)"', m[1])]
    refs += [Ref(f, None, "reads") for f in dict.fromkeys([*columns.values(), *selected])]
    counted = []
    for name, dax in measures:
        for col, inside, single in re.findall(r"\w+\[([^\]]+)\]\s*(?:IN\s*\{([^}]*)\}|=\s*(\"[^\"]*\"))", dax):
            refs += [Ref(columns.get(col, col), v, "compares") for v in re.findall(r'"([^"]*)"', inside or single)]
        if m := MEASURE.match(dax):
            counted.append(
                {
                    "name": name,
                    "sum": columns.get(m[2]) if m[2] else None,
                    "by": columns.get(m[4], m[4]),
                    "values": re.findall(r'"([^"]*)"', m[5] or m[6]),
                }
            )
    return Part(
        "report", path, head[1].strip(), {"columns": columns, "measures": counted, "used": [d for _, d in measures]}, refs
    )


@lru_cache(maxsize=512)
def read(path: str, text: str) -> tuple[Part | None, str]:
    """One file as a part, or the reason it could not be read."""
    try:
        if path.endswith(".json"):
            return _cloud_flow(text, path), ""
        if path.endswith(".tmdl"):
            return _report(text, path), ""
        if not path.endswith("-meta.xml"):
            return None, "not a file type this page reads (-meta.xml, .json or .tmdl)"
        root = _xml(text)
        if root.tag == "CustomField":
            name, values = _get(root, "fullName"), None
            if (defined := root.find("valueSet/valueSetDefinition")) is not None:
                values = [_get(v, "fullName") for v in defined.findall("value") if _get(v, "isActive", "true") == "true"]
            body = {"type": _get(root, "type"), "values": values, "required": _get(root, "required") == "true", "label": _get(root, "label") or name,
                    "restricted": _get(root, "valueSet/restricted") == "true"}  # fmt: skip
            return Part("field", path, name, body), ""
        if root.tag == "ValidationRule":
            if _get(root, "active") != "true":
                return None, ""
            test = parse(_get(root, "errorConditionFormula"))
            return Part(
                "rule", path, _get(root, "fullName"), {"test": test, "message": _get(root, "errorMessage")}, _refs(test)
            ), ""
        if root.tag == "Flow":
            return _flow(root, path), ""
        return None, f"{root.tag} files are not read here"
    except Unsupported as e:
        return None, str(e)
    except (ValueError, RecursionError):
        return None, "a value in this file cannot be read"


def build(files: dict[str, str]) -> Org:
    org = Org()
    objects: dict[str, int] = {}
    for path in sorted(files):
        part, why = read(path, files[path])
        if why:
            org.problems.append({"file": path, "why": why})
        if part is None:
            continue
        if part.kind == "field":
            org.fields[part.name] = part.body
            if m := re.search(r"objects/([^/]+)/", path):
                objects[m[1]] = objects.get(m[1], 0) + 1
        org.parts.append(part)
    org.object = max(objects, key=objects.get) if objects else ""
    for p in list(org.parts):
        other = (p.kind == "flow" and p.body["object"] != org.object) or (
            p.kind == "cloud flow" and p.body["tables"] - {org.object}
        )
        if other:
            org.parts.remove(p)
            org.problems.append(
                {"file": p.path, "why": f"it works on another object than {org.object or 'the one in the files'}"}
            )
    return org
