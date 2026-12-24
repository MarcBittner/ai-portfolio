"""Read CloudFormation templates and find what points at what."""
import json
import re

import yaml

from .errors import InputError

LOADER = getattr(yaml, "CSafeLoader", yaml.SafeLoader)
SUB = re.compile(r"\$\{([^!][^}]*)\}")
MAX_CHARS = 1_000_000


def _value(node: yaml.Node):
    # Every scalar stays text: YAML would read engine version 14.10 as the number 14.1.
    if isinstance(node, yaml.ScalarNode):
        out = node.value
    elif isinstance(node, yaml.SequenceNode):
        out = [_value(n) for n in node.value]
    else:
        out = {}
        for k, v in node.value:
            if not isinstance(k, yaml.ScalarNode):
                raise InputError("a mapping key is not plain text")
            if k.value in out:
                raise InputError(f"'{k.value}' appears twice, near line {k.start_mark.line + 1}")
            out[k.value] = _value(v)
    if node.tag.startswith("!") and not node.tag.startswith("!!"):
        name = node.tag[1:]
        out = {name if name in ("Ref", "Condition") else f"Fn::{name}": out}
    if isinstance(out, dict) and set(out) == {"Fn::GetAtt"}:
        target = out["Fn::GetAtt"]
        if isinstance(target, str):
            out = {"Fn::GetAtt": target.split(".", 1)}
    return out


def compose(text: str) -> yaml.MappingNode:
    if len(text) > MAX_CHARS:
        raise InputError("the template is over 1 MB, the service's own limit")
    try:
        for event in yaml.parse(text, Loader=LOADER):
            if isinstance(event, yaml.AliasEvent) or getattr(event, "anchor", None):
                raise InputError("CloudFormation does not accept YAML anchors or aliases")
        node = yaml.compose(text, Loader=LOADER)
    except (yaml.YAMLError, RecursionError, ValueError) as err:
        mark = getattr(err, "problem_mark", None)
        where = f" near line {mark.line + 1}" if mark else ""
        raise InputError(f"this is not valid YAML or JSON{where}") from None
    if not isinstance(node, yaml.MappingNode):
        raise InputError("a template has to be a mapping with a Resources section")
    return node


def normal_text(text: str) -> str:
    """JSON goes through its own parser first, because YAML refuses tabs."""
    if text.lstrip().startswith("{"):
        try:
            return json.dumps(json.loads(text), indent=2)
        except (ValueError, RecursionError):
            pass
    return text


def parse(text: str) -> dict:
    tree = _value(compose(normal_text(text)))
    resources = tree.get("Resources")
    if not isinstance(resources, dict) or not resources:
        raise InputError("the template has no Resources section")
    for name, body in resources.items():
        if not isinstance(body, dict) or not isinstance(body.get("Type"), str):
            raise InputError(f"resource {name} has no Type")
        if not isinstance(body.get("Properties", {}), dict):
            raise InputError(f"the Properties of {name} are not a mapping")
    for section in ("Parameters", "Outputs", "Conditions", "Mappings"):
        if not isinstance(tree.get(section, {}), dict):
            raise InputError(f"{section} is not a mapping")
    return tree


def pointers(node, top: bool = True):
    """Yield (name, attribute) for every Ref, GetAtt, Sub and DependsOn below this node."""
    if isinstance(node, list):
        for item in node:
            yield from pointers(item, False)
    elif isinstance(node, dict):
        for key, value in node.items():
            if key == "Ref" and isinstance(value, str):
                yield value, ""
            elif key == "Fn::GetAtt" and isinstance(value, list) and value and isinstance(value[0], str):
                yield value[0], ".".join(str(v) for v in value[1:])
            elif key == "Fn::Sub":
                text, local = value, {}
                if isinstance(value, list) and len(value) == 2 and isinstance(value[1], dict):
                    text, local = value
                    yield from pointers(local, False)
                for name in SUB.findall(text) if isinstance(text, str) else []:
                    if name not in local and "::" not in name:
                        head, _, attribute = name.partition(".")
                        yield head, attribute
            elif key == "DependsOn" and top:
                for name in [value] if isinstance(value, str) else value:
                    if isinstance(name, str):
                        yield name, ""
            else:
                yield from pointers(value, False)


def references(body) -> set[str]:
    return {name for name, _ in pointers(body) if not name.startswith("AWS::")}


def flat(node, path: str = "") -> dict[str, object]:
    """Settings by path. A function call such as Ref counts as one value."""
    if isinstance(node, list) and node and all(isinstance(n, dict) and len(n) > 1 for n in node):
        node = {str(i): n for i, n in enumerate(node)}
    if isinstance(node, dict) and node and not (len(node) == 1 and next(iter(node)).startswith(("Fn::", "Ref"))):
        out: dict = {}
        for key, value in node.items():
            out |= flat(value, f"{path}.{key}" if path else key)
        return out
    return {path: node}


def show(value) -> str:
    if value is None:
        return "not set"
    text = value if isinstance(value, str) else json.dumps(value)
    return text if len(text) <= 80 else text[:77] + "..."


def differences(old: dict, new: dict) -> dict[str, tuple]:
    a, b = flat(old.get("Properties", {})), flat(new.get("Properties", {}))
    return {k: (a.get(k), b.get(k)) for k in {**a, **b} if a.get(k) != b.get(k)}
