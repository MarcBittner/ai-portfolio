"""Parser and printer for the JSX subset the agent edits: elements, string/number/boolean props, text."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

Value = str | int | bool
NAME = re.compile(r"[A-Za-z][A-Za-z0-9]*")
ATTR = re.compile(r"[a-z][a-zA-Z0-9]*")


class ParseError(ValueError):
    pass


@dataclass
class Node:
    tag: str
    props: dict[str, Value] = field(default_factory=dict)
    children: list[Node | str] = field(default_factory=list)

    @property
    def id(self) -> str:
        return str(self.props.get("id", ""))

    def elements(self) -> list[Node]:
        return [c for c in self.children if isinstance(c, Node)]

    @property
    def text(self) -> str:
        return " ".join(c for c in self.children if isinstance(c, str))


class _Parser:
    def __init__(self, src: str):
        self.s = src
        self.i = 0

    def ws(self) -> None:
        while self.i < len(self.s) and self.s[self.i].isspace():
            self.i += 1

    def peek(self, t: str) -> bool:
        return self.s.startswith(t, self.i)

    def expect(self, t: str) -> None:
        if not self.peek(t):
            raise ParseError(f"expected {t!r} at offset {self.i}")
        self.i += len(t)

    def name(self, rx: re.Pattern[str]) -> str:
        m = rx.match(self.s, self.i)
        if not m:
            raise ParseError(f"expected a name at offset {self.i}")
        self.i = m.end()
        return m.group()

    def value(self) -> Value:
        if self.peek('"'):
            j = self.s.find('"', self.i + 1)
            if j < 0:
                raise ParseError("unterminated string")
            v = self.s[self.i + 1 : j]
            self.i = j + 1
            return v
        if self.peek("{"):
            j = self.s.find("}", self.i)
            if j < 0:
                raise ParseError("unterminated expression")
            raw = self.s[self.i + 1 : j].strip()
            self.i = j + 1
            if raw in ("true", "false"):
                return raw == "true"
            if re.fullmatch(r"-?\d+", raw):
                return int(raw)
            raise ParseError(f"only literals are allowed inside braces, got {raw!r}")
        raise ParseError(f"expected a prop value at offset {self.i}")

    def element(self) -> Node:
        self.expect("<")
        tag = self.name(NAME)
        props: dict[str, Value] = {}
        while True:
            self.ws()
            if self.peek("/>"):
                self.i += 2
                return Node(tag, props)
            if self.peek(">"):
                self.i += 1
                break
            key = self.name(ATTR)
            if key in props:
                raise ParseError(f"duplicate prop {key!r} on {tag}")
            self.ws()
            if self.peek("="):
                self.i += 1
                self.ws()
                props[key] = self.value()
            else:
                props[key] = True
        children: list[Node | str] = []
        while True:
            if self.i >= len(self.s):
                raise ParseError(f"unclosed <{tag}>")
            if self.peek("</"):
                self.i += 2
                close = self.name(NAME)
                self.ws()
                self.expect(">")
                if close != tag:
                    raise ParseError(f"</{close}> closes <{tag}>")
                return Node(tag, props, children)
            if self.peek("<"):
                children.append(self.element())
                continue
            j = self.i
            while j < len(self.s) and self.s[j] not in "<{":
                j += 1
            if j < len(self.s) and self.s[j] == "{":
                raise ParseError("expressions in text are not supported")
            text = " ".join(self.s[self.i : j].split())
            self.i = j
            if text:
                children.append(text)


def parse(src: str) -> Node:
    p = _Parser(src)
    p.ws()
    root = p.element()
    p.ws()
    if p.i != len(src):
        raise ParseError("only one root element is allowed")
    return root


def _attrs(node: Node) -> str:
    out = []
    for k, v in node.props.items():
        if v is True:
            out.append(k)
        elif v is False:
            out.append(f"{k}={{false}}")
        elif isinstance(v, int):
            out.append(f"{k}={{{v}}}")
        else:
            out.append(f'{k}="{v}"')
    return "".join(" " + a for a in out)


def dumps(node: Node, depth: int = 0) -> str:
    pad = "  " * depth
    head = f"<{node.tag}{_attrs(node)}"
    if not node.children:
        return f"{pad}{head} />"
    if all(isinstance(c, str) for c in node.children):
        return f"{pad}{head}>{node.text}</{node.tag}>"
    lines = [f"{pad}{head}>"]
    for c in node.children:
        lines.append(f"{pad}  {c}" if isinstance(c, str) else dumps(c, depth + 1))
    lines.append(f"{pad}</{node.tag}>")
    return "\n".join(lines)


def walk(node: Node, parent: Node | None = None):
    yield node, parent
    for c in node.elements():
        yield from walk(c, node)


def find(root: Node, node_id: str) -> tuple[Node, Node | None] | None:
    for n, p in walk(root):
        if n.id == node_id:
            return n, p
    return None
