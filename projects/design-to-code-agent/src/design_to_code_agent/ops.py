"""Validated edit operations on the component tree. The model proposes; this module decides."""

from __future__ import annotations

import copy
import re
from dataclasses import dataclass

from . import schema
from .jsx import Node, find, walk

KINDS = ("set_prop", "set_text", "insert", "remove")
ID_RE = re.compile(r"[a-z][a-z0-9-]{0,31}")


class OpError(ValueError):
    pass


@dataclass
class Result:
    root: Node | None
    ok: bool
    code: str = "ok"
    reason: str = ""
    touched: str = ""


def normalize(raw: object) -> dict:
    """Shape check for an operation that came from a model or the client."""
    if not isinstance(raw, dict) or raw.get("kind") not in KINDS:
        raise OpError("operation must be an object with kind set_prop, set_text, insert or remove")
    op = {"kind": raw["kind"]}
    fields = {
        "set_prop": ("node", "prop", "value"),
        "set_text": ("node", "text"),
        "insert": ("parent", "tag", "props", "text", "index"),
        "remove": ("node",),
    }[op["kind"]]
    for f in fields:
        if f in raw:
            op[f] = raw[f]
    required = {"set_prop": ("node", "prop", "value"), "set_text": ("node", "text"),
                "insert": ("parent", "tag"), "remove": ("node",)}[op["kind"]]
    for f in required:
        if f not in op:
            raise OpError(f"{op['kind']} needs {f}")
    for f in ("node", "parent", "prop", "tag", "text"):
        if f in op and not isinstance(op[f], str):
            raise OpError(f"{f} must be text")
    if "props" in op and not isinstance(op["props"], dict):
        raise OpError("props must be an object")
    if "index" in op and (isinstance(op["index"], bool) or not isinstance(op["index"], int)):
        raise OpError("index must be a whole number")
    return op


def describe(op: dict) -> str:
    k = op["kind"]
    if k == "set_prop":
        return f"set {op['prop']}={op['value']!r} on {op['node']}"
    if k == "set_text":
        return f"set text of {op['node']} to {op['text']!r}"
    if k == "insert":
        return f"insert <{op['tag']}> into {op['parent']}" + (f" ({op['text']!r})" if op.get("text") else "")
    return f"remove {op['node']}"


def _locked(root: Node, node_id: str) -> bool:
    """A node is engineering-owned when it or any ancestor says so."""
    def visit(n: Node, inherited: bool) -> bool | None:
        here = inherited or n.props.get("owner") == "engineering"
        if n.id == node_id:
            return here
        for c in n.elements():
            r = visit(c, here)
            if r is not None:
                return r
        return None
    return bool(visit(root, False))


def _count(root: Node) -> int:
    return sum(1 for _ in walk(root))


def _fresh_id(root: Node, tag: str) -> str:
    taken = {n.id for n, _ in walk(root)}
    i = 1
    while f"{tag.lower()}-{i}" in taken:
        i += 1
    return f"{tag.lower()}-{i}"


def _fail(code: str, reason: str) -> Result:
    return Result(None, False, code, reason)


def apply(root: Node, raw: object, role: str) -> Result:
    try:
        op = normalize(raw)
    except OpError as e:
        return _fail("malformed", str(e))
    tree = copy.deepcopy(root)
    kind = op["kind"]
    target_id = op["parent"] if kind == "insert" else op["node"]
    hit = find(tree, target_id)
    if hit is None:
        return _fail("unknown_node", f"no node with id {target_id!r}")
    node, parent = hit
    if role != "engineer" and _locked(tree, target_id):
        return _fail("locked", f"{target_id} is owned by engineering; the designer seat cannot change it")

    if kind == "set_prop":
        prop, value = op["prop"], op["value"]
        spec = schema.prop_spec(node.tag, prop)
        if spec is None:
            return _fail("unknown_prop", f"{node.tag} has no prop {prop!r} in the design system")
        if prop in schema.PROTECTED and (prop == "id" or role != "engineer"):
            return _fail("protected_prop", f"{prop} can only be changed by the engineer seat" if prop != "id"
                         else "ids are fixed")
        if (reason := schema.check_value(spec, value)):
            return _fail("bad_value", f"{prop}: {reason}")
        node.props[prop] = value
        return Result(tree, True, touched=node.id)

    if kind == "set_text":
        comp = schema.COMPONENTS[node.tag]
        if not comp.text or node.elements():
            return _fail("not_text_node", f"{node.tag} does not hold text")
        text = op["text"].strip()
        if not text or len(text) > schema.MAX_TEXT or schema.FORBIDDEN_CHARS & set(text):
            return _fail("bad_value", f"text must be 1-{schema.MAX_TEXT} characters without markup")
        node.children = [text]
        return Result(tree, True, touched=node.id)

    if kind == "remove":
        if parent is None:
            return _fail("root", "the page root cannot be removed")
        parent.children.remove(node)
        return Result(tree, True, touched=parent.id)

    tag = op["tag"]
    comp = schema.COMPONENTS.get(tag)
    if comp is None:
        return _fail("unknown_tag", f"{tag!r} is not a component in the design system")
    if tag not in schema.COMPONENTS[node.tag].children:
        return _fail("bad_nesting", f"{tag} cannot go inside {node.tag}")
    if _count(tree) >= schema.MAX_NODES:
        return _fail("too_large", "the tree is at its size limit")
    props = dict(op.get("props") or {})
    if "owner" in props and role != "engineer":
        return _fail("protected_prop", "owner can only be set by the engineer seat")
    for k, v in props.items():
        spec = schema.prop_spec(tag, k)
        if spec is None:
            return _fail("unknown_prop", f"{tag} has no prop {k!r} in the design system")
        if (reason := schema.check_value(spec, v)):
            return _fail("bad_value", f"{k}: {reason}")
    nid = props.pop("id", None) or _fresh_id(tree, tag)
    if not ID_RE.fullmatch(str(nid)) or find(tree, str(nid)):
        return _fail("bad_value", f"id {nid!r} is invalid or already used")
    new = Node(tag, {"id": nid, **props})
    text = op.get("text")
    if text:
        if not comp.text or len(text) > schema.MAX_TEXT or schema.FORBIDDEN_CHARS & set(text):
            return _fail("bad_value", f"{tag} cannot take that text")
        new.children = [text.strip()]
    index = op.get("index", -1)
    n = len(node.children)
    pos = n if index < 0 or index > n else index
    node.children.insert(pos, new)
    return Result(tree, True, touched=str(nid))
