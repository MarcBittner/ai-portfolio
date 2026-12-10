"""Reader for the KiCad netlist export format (S-expressions)."""

from __future__ import annotations

import re

MAX_BYTES = 200_000
MAX_PARTS = 500
_TOKEN = re.compile(r'\(|\)|"(?:\\.|[^"\\])*"|[^\s()"]+')


class NetlistError(ValueError):
    pass


def _sexpr(text: str) -> list:
    stack: list[list] = [[]]
    for tok in _TOKEN.findall(text):
        if tok == "(":
            if len(stack) > 40:
                raise NetlistError("nesting too deep")
            stack.append([])
        elif tok == ")":
            if len(stack) == 1:
                raise NetlistError("unbalanced parentheses")
            node = stack.pop()
            stack[-1].append(node)
        elif tok.startswith('"'):
            stack[-1].append(re.sub(r"\\(.)", r"\1", tok[1:-1]))
        else:
            stack[-1].append(tok)
    if len(stack) != 1:
        raise NetlistError("unbalanced parentheses")
    return stack[0]


def _children(node: list, name: str) -> list[list]:
    return [c for c in node if isinstance(c, list) and c and c[0] == name]


def _value(node: list, name: str, default: str = "") -> str:
    for c in _children(node, name):
        if len(c) > 1 and isinstance(c[1], str):
            return c[1]
    return default


def parse(text: str) -> dict:
    """Returns {parts: {ref: {value, footprint, fields}}, nets: {name: [{ref, pin, function}]}}."""
    if len(text.encode()) > MAX_BYTES:
        raise NetlistError(f"file is over {MAX_BYTES // 1000} kB")
    tree = _sexpr(text)
    root = next((n for n in tree if isinstance(n, list) and n[:1] == ["export"]), None)
    if root is None:
        raise NetlistError("not a KiCad netlist: no (export ...) block")
    parts: dict[str, dict] = {}
    for block in _children(root, "components"):
        for comp in _children(block, "comp"):
            ref = _value(comp, "ref")
            if not ref:
                raise NetlistError("a component has no ref")
            if ref in parts:
                raise NetlistError(f"duplicate reference {ref}")
            fields = {}
            for fb in _children(comp, "fields"):
                for f in _children(fb, "field"):
                    strings = [x for x in f[1:] if isinstance(x, str)]
                    key = _value(f, "name")
                    if key and strings:
                        fields[key] = strings[-1]
            parts[ref] = {"value": _value(comp, "value"), "footprint": _value(comp, "footprint"), "fields": fields}
    if not parts:
        raise NetlistError("no components found")
    if len(parts) > MAX_PARTS:
        raise NetlistError(f"over {MAX_PARTS} parts")
    nets: dict[str, list[dict]] = {}
    for block in _children(root, "nets"):
        for net in _children(block, "net"):
            name = _value(net, "name")
            pins = []
            for node in _children(net, "node"):
                ref = _value(node, "ref")
                if ref not in parts:
                    raise NetlistError(f"net {name} uses unknown part {ref}")
                pins.append({"ref": ref, "pin": _value(node, "pin"), "function": _value(node, "pinfunction")})
            if name:
                nets[name] = pins
    if not nets:
        raise NetlistError("no nets found")
    return {"parts": parts, "nets": nets}
