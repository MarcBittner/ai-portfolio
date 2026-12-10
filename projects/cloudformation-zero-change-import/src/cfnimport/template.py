"""Reads a CloudFormation template (JSON or YAML, including !Ref style short tags)."""

from __future__ import annotations

import yaml

MAX_CHARS = 60_000


class BadInput(Exception):
    pass


class _Loader(yaml.SafeLoader):
    def compose_node(self, parent, index):
        # aliases let a small paste expand into gigabytes
        if self.check_event(yaml.events.AliasEvent):
            raise BadInput("YAML aliases are not accepted")
        return super().compose_node(parent, index)


def _tag(loader, suffix, node):
    if isinstance(node, yaml.ScalarNode):
        value = loader.construct_scalar(node)
    elif isinstance(node, yaml.SequenceNode):
        value = loader.construct_sequence(node, deep=True)
    else:
        value = loader.construct_mapping(node, deep=True)
    return {suffix if suffix == "Ref" else f"Fn::{suffix}": value}


_Loader.add_multi_constructor("!", _tag)


def load(text: str) -> dict:
    if len(text) > MAX_CHARS:
        raise BadInput("template too large for this demo")
    try:
        doc = yaml.load(text, Loader=_Loader)  # noqa: S506 - SafeLoader subclass
    except (yaml.YAMLError, RecursionError, ValueError, TypeError) as exc:
        raise BadInput(f"cannot read the template: {str(exc).splitlines()[0]}") from exc
    resources = doc.get("Resources") if isinstance(doc, dict) else None
    if not isinstance(resources, dict) or not resources:
        raise BadInput("no Resources section: paste a CloudFormation template")
    if len(resources) > 60:
        raise BadInput("this demo handles up to 60 resources")
    for name, body in resources.items():
        if not isinstance(body, dict) or not isinstance(body.get("Type"), str) or not isinstance(body.get("Properties", {}), dict):
            raise BadInput(f"resource {name} needs a Type and, optionally, a Properties map")
    return doc


UNRESOLVED = "(set at deploy time)"


def resolve(value, params: dict):
    """Replace Ref to a parameter with its default; anything only AWS knows becomes UNRESOLVED."""
    if isinstance(value, dict):
        if len(value) == 1:
            key, arg = next(iter(value.items()))
            if key == "Ref":
                p = params.get(arg) if isinstance(arg, str) else None
                return p["Default"] if isinstance(p, dict) and "Default" in p else UNRESOLVED
            if str(key).startswith("Fn::"):
                return UNRESOLVED
        return {str(k): resolve(v, params) for k, v in value.items()}
    if isinstance(value, list):
        return [resolve(v, params) for v in value]
    return value
