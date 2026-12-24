"""A parser for the Terraform language. Expressions become a small tree that evaluate.py can run."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any


class HclError(Exception):
    def __init__(self, message: str, line: int = 0, file: str = ""):
        super().__init__(message)
        self.message, self.line, self.file = message, line, file

    def __str__(self) -> str:
        where = f"{self.file or 'input'} line {self.line}: " if self.line else ""
        return where + self.message


@dataclass(frozen=True)
class Lit:
    value: Any


@dataclass(frozen=True)
class Template:
    parts: tuple


@dataclass(frozen=True)
class Var:
    name: str


@dataclass(frozen=True)
class Attr:
    of: Any
    name: str


@dataclass(frozen=True)
class Index:
    of: Any
    key: Any


@dataclass(frozen=True)
class Splat:
    of: Any
    then: tuple


@dataclass(frozen=True)
class Unary:
    op: str
    of: Any


@dataclass(frozen=True)
class Binary:
    op: str
    left: Any
    right: Any


@dataclass(frozen=True)
class Cond:
    test: Any
    yes: Any
    no: Any


@dataclass(frozen=True)
class Call:
    name: str
    args: tuple
    spread: bool = False


@dataclass(frozen=True)
class ListOf:
    items: tuple


@dataclass(frozen=True)
class MapOf:
    items: tuple


@dataclass(frozen=True)
class For:
    names: tuple
    source: Any
    key: Any
    value: Any
    test: Any
    group: bool = False


@dataclass(frozen=True)
class NotSupported:
    what: str


@dataclass
class Body:
    attrs: dict[str, Any] = field(default_factory=dict)
    blocks: list[Block] = field(default_factory=list)
    lines: dict[str, int] = field(default_factory=dict, compare=False)

    def all(self, kind: str) -> list[Block]:
        return [b for b in self.blocks if b.kind == kind]


@dataclass
class Block:
    kind: str
    labels: list[str]
    body: Body
    line: int = field(default=0, compare=False)
    file: str = field(default="", compare=False)


@dataclass
class Token:
    kind: str  # name, number, string, op, newline, end
    value: Any
    line: int


NAME = re.compile(r"[A-Za-z_][\w-]*")
NUMBER = re.compile(r"\d+(\.\d+)?([eE][+-]?\d+)?")
OPS = ("...", "=>", "==", "!=", "<=", ">=", "&&", "||", *"{}[]()=.,:?!<>+-*/%")
HEREDOC = re.compile(r"<<(-?)([A-Za-z_]\w*)[ \t]*\r?\n")
ESCAPES = {"n": "\n", "r": "\r", "t": "\t", '"': '"', "\\": "\\"}
MAX_DEPTH = 60


class Lexer:
    def __init__(self, text: str):
        self.text, self.pos, self.line = text, 0, 1

    def fail(self, message: str):
        raise HclError(message, self.line)

    def tokens(self, inside_template: bool = False, depth: int = 0) -> list[Token]:
        if depth > MAX_DEPTH:
            self.fail("nested too deeply")
        out: list[Token] = []
        braces = 0
        text = self.text
        while self.pos < len(text):
            c = text[self.pos]
            if c == "\n":
                out.append(Token("newline", "\n", self.line))
                self.line += 1
                self.pos += 1
            elif c in " \t\r\ufeff":
                self.pos += 1
            elif c == "#" or text.startswith("//", self.pos):
                end = text.find("\n", self.pos)
                self.pos = len(text) if end < 0 else end
            elif text.startswith("/*", self.pos):
                end = text.find("*/", self.pos)
                if end < 0:
                    self.fail("comment is never closed")
                self.line += text.count("\n", self.pos, end)
                self.pos = end + 2
            elif c == '"':
                line = self.line
                self.pos += 1
                out.append(Token("string", self.quoted(depth), line))
            elif m := HEREDOC.match(text, self.pos):
                out.append(Token("string", self.heredoc(m, depth), self.line))
            elif m := NAME.match(text, self.pos):
                out.append(Token("name", m[0], self.line))
                self.pos = m.end()
            elif m := NUMBER.match(text, self.pos):
                if len(m[0]) > 40:
                    self.fail("number is too long")
                out.append(Token("number", number(m[0]), self.line))
                self.pos = m.end()
            else:
                op = next((o for o in OPS if text.startswith(o, self.pos)), None)
                if op is None:
                    self.fail(f"unexpected character {c!r}")
                if inside_template and op == "}" and braces == 0:
                    self.pos += 1
                    out.append(Token("end", "", self.line))
                    return out
                braces += (op == "{") - (op == "}")
                out.append(Token("op", op, self.line))
                self.pos += len(op)
        if inside_template:
            self.fail("${ is never closed")
        out.append(Token("end", "", self.line))
        return out

    def quoted(self, depth: int):
        parts: list = []
        buffer = ""
        while True:
            if self.pos >= len(self.text) or self.text[self.pos] == "\n":
                self.fail("string is never closed")
            c = self.text[self.pos]
            if c == '"':
                self.pos += 1
                return template(parts, buffer)
            if c == "\\":
                following = self.text[self.pos + 1 : self.pos + 2]
                if following in ("u", "U"):
                    size = 4 if following == "u" else 8
                    digits = self.text[self.pos + 2 : self.pos + 2 + size]
                    if not re.fullmatch(f"[0-9a-fA-F]{{{size}}}", digits) or int(digits, 16) > 0x10FFFF:
                        self.fail("bad unicode escape")
                    buffer += chr(int(digits, 16))
                    self.pos += 2 + size
                    continue
                if following not in ESCAPES or not following:
                    self.fail(f"unknown escape \\{following}")
                buffer += ESCAPES[following]
                self.pos += 2
                continue
            buffer = self.text_or_hole(parts, buffer, depth)

    def text_or_hole(self, parts: list, buffer: str, depth: int) -> str:
        """Takes one character, one escaped ${ or one ${ hole }, and returns the text collected so far."""
        text, pos = self.text, self.pos
        if text.startswith(("$${", "%%{"), pos):
            self.pos += 3
            return buffer + text[pos + 1 : pos + 3]
        if text.startswith(("${", "%{"), pos):
            directive = text[pos] == "%"
            self.pos += 2
            if text.startswith("~", self.pos):
                self.fail("whitespace stripping (~) in a template is not supported")
            tokens = self.tokens(inside_template=True, depth=depth + 1)
            if buffer:
                parts.append(buffer)
            parts.append(NotSupported("a %{ } template directive") if directive else Parser(tokens).whole(depth + 1))
            return ""
        self.line += text[pos] == "\n"
        self.pos += 1
        return buffer + text[pos]

    def heredoc(self, m: re.Match, depth: int):
        end = re.compile(rf"^[ \t]*{m[2]}[ \t]*\r?$", re.MULTILINE).search(self.text, m.end())
        if not end:
            self.fail(f"heredoc {m[2]} is never closed")
        raw = self.text[m.end() : end.start()].replace("\r\n", "\n")
        if m[1]:
            lines = raw.split("\n")
            indent = min((len(x) - len(x.lstrip(" \t")) for x in lines if x.strip()), default=0)
            raw = "\n".join(x[indent:] for x in lines)
        inner = Lexer(raw)
        inner.line = self.line + 1
        parts: list = []
        buffer = ""
        while inner.pos < len(raw):
            buffer = inner.text_or_hole(parts, buffer, depth)
        self.line += self.text.count("\n", self.pos, end.end())
        self.pos = end.end()
        return template(parts, buffer)


def number(text: str):
    value = float(text)
    return int(value) if value.is_integer() and abs(value) < 1e15 else value


def template(parts: list, buffer: str):
    if not parts:
        return Lit(buffer)
    if buffer:
        parts.append(buffer)
    # "${x}" on its own keeps the type of x, as in Terraform.
    if len(parts) == 1:
        return parts[0]
    return Template(tuple(parts))


LEVELS = [("||",), ("&&",), ("==", "!="), ("<", ">", "<=", ">="), ("+", "-"), ("*", "/", "%")]
KEYWORDS = {"true": True, "false": False, "null": None}


class Parser:
    def __init__(self, tokens: list[Token], file: str = ""):
        self.tokens, self.i, self.file = tokens, 0, file
        self.newlines_matter = [True]
        self.depth = 0

    def fail(self, message: str, token: Token | None = None):
        raise HclError(message, (token or self.peek()).line, self.file)

    def peek(self) -> Token:
        if not self.newlines_matter[-1]:
            self.skip_newlines()
        return self.tokens[self.i]

    def next(self) -> Token:
        token = self.peek()
        if token.kind != "end":
            self.i += 1
        return token

    def skip_newlines(self):
        while self.tokens[self.i].kind == "newline":
            self.i += 1

    def at(self, *ops: str) -> bool:
        token = self.peek()
        return token.kind == "op" and token.value in ops

    def take(self, op: str) -> Token:
        if not self.at(op):
            found = self.peek()
            what = "the end of the line" if found.kind == "newline" else "the end" if found.kind == "end" else (
                "a string" if found.kind == "string" else repr(found.value))
            self.fail(f"expected {op!r}, found {what}")
        return self.next()

    def name(self) -> Token:
        token = self.next()
        if token.kind != "name":
            self.fail("expected a name", token)
        return token

    # ---- blocks and attributes

    def body(self, top: bool = False) -> Body:
        body = Body()
        self.newlines_matter.append(True)
        while True:
            self.skip_newlines()
            token = self.peek()
            if token.kind == "end":
                if not top:
                    self.fail("block is never closed with }")
                break
            if self.at("}"):
                if top:
                    self.fail("unexpected }")
                break
            name = self.name()
            if self.at("="):
                self.next()
                if name.value in body.attrs:
                    self.fail(f"{name.value} is set twice", name)
                body.attrs[name.value] = self.expr()
                body.lines[name.value] = name.line
                if self.peek().kind not in ("newline", "end") and not self.at("}"):
                    self.fail("expected a new line after the value")
                continue
            labels = []
            while self.peek().kind in ("string", "name"):
                label = self.next()
                if label.kind == "string" and not isinstance(label.value, Lit):
                    self.fail("a block label cannot contain ${ }", label)
                labels.append(label.value.value if label.kind == "string" else label.value)
            self.take("{")
            self.depth += 1
            if self.depth > MAX_DEPTH:
                self.fail("nested too deeply")
            inner = self.body()
            self.depth -= 1
            self.take("}")
            body.blocks.append(Block(name.value, labels, inner, name.line, self.file))
        self.newlines_matter.pop()
        return body

    # ---- expressions

    def whole(self, depth: int = 0):
        self.depth = depth
        self.newlines_matter = [False]
        value = self.expr()
        if self.peek().kind != "end":
            self.fail("unexpected text after the expression")
        return value

    def expr(self):
        self.depth += 1
        if self.depth > MAX_DEPTH:
            self.fail("nested too deeply")
        value = self.binary(0)
        if self.at("?"):
            self.next()
            yes = self.expr()
            self.take(":")
            value = Cond(value, yes, self.expr())
        self.depth -= 1
        return value

    def binary(self, level: int):
        if level == len(LEVELS):
            return self.unary()
        left = self.binary(level + 1)
        while self.at(*LEVELS[level]):
            left = Binary(self.next().value, left, self.binary(level + 1))
        return left

    def unary(self):
        ops = []
        while self.at("!", "-"):
            ops.append(self.next().value)
            if len(ops) > 4:
                self.fail("too many signs in a row")
        value = self.traversal()
        for op in reversed(ops):
            value = Unary(op, value)
        return value

    def traversal(self):
        value = self.primary()
        steps = 0
        while True:
            steps += 1
            if steps > MAX_DEPTH:
                self.fail("nested too deeply")
            if self.at("."):
                self.next()
                if self.at("*"):
                    self.next()
                    return self.splat(value)
                token = self.next()
                if token.kind == "number" and isinstance(token.value, int):
                    value = Index(value, Lit(token.value))
                elif token.kind == "name":
                    value = Attr(value, token.value)
                else:
                    self.fail("expected a name after the dot", token)
            elif self.at("["):
                self.next()
                self.newlines_matter.append(False)
                if self.at("*"):
                    self.next()
                    self.take("]")
                    self.newlines_matter.pop()
                    return self.splat(value)
                key = self.expr()
                self.take("]")
                self.newlines_matter.pop()
                value = Index(value, key)
            else:
                return value

    def splat(self, value):
        then = []
        while self.at("."):
            self.next()
            then.append(self.name().value)
        if self.at("["):
            return NotSupported("an index after a splat")
        return Splat(value, tuple(then))

    def primary(self):
        token = self.next()
        if token.kind == "number":
            return Lit(token.value)
        if token.kind == "string":
            return token.value
        if token.kind == "name":
            if self.at("("):
                return self.call(token.value)
            if token.value in KEYWORDS:
                return Lit(KEYWORDS[token.value])
            return Var(token.value)
        if token.kind == "op" and token.value == "(":
            self.newlines_matter.append(False)
            value = self.expr()
            self.take(")")
            self.newlines_matter.pop()
            return value
        if token.kind == "op" and token.value == "[":
            return self.list()
        if token.kind == "op" and token.value == "{":
            return self.map()
        self.fail("expected a value", token)

    def call(self, name: str):
        self.take("(")
        self.newlines_matter.append(False)
        args, spread = [], False
        while not self.at(")"):
            args.append(self.expr())
            if self.at("..."):
                self.next()
                spread = True
                break
            if not self.at(","):
                break
            self.next()
        self.take(")")
        self.newlines_matter.pop()
        return Call(name, tuple(args), spread)

    def is_for(self) -> bool:
        self.skip_newlines()
        following = self.tokens[min(self.i + 1, len(self.tokens) - 1)]
        return self.tokens[self.i].kind == "name" and self.tokens[self.i].value == "for" and following.kind == "name"

    def list(self):
        self.newlines_matter.append(False)
        if self.is_for():
            value = self.comprehension("]", is_map=False)
        else:
            items = []
            while not self.at("]"):
                items.append(self.expr())
                if not self.at(","):
                    break
                self.next()
            value = ListOf(tuple(items))
        self.take("]")
        self.newlines_matter.pop()
        return value

    def map(self):
        if self.is_for():
            self.newlines_matter.append(False)
            value = self.comprehension("}", is_map=True)
            self.take("}")
            self.newlines_matter.pop()
            return value
        self.newlines_matter.append(True)
        items = []
        while True:
            self.skip_newlines()
            if self.at("}"):
                break
            key = self.expr()
            if isinstance(key, Var):
                key = Lit(key.name)
            if not self.at("=", ":"):
                self.fail("expected = after the key")
            self.next()
            items.append((key, self.expr()))
            if self.at(","):
                self.next()
            elif self.peek().kind != "newline" and not self.at("}"):
                self.fail("expected a comma or a new line after the value")
        self.take("}")
        self.newlines_matter.pop()
        return MapOf(tuple(items))

    def comprehension(self, end: str, is_map: bool):
        self.next()
        names = [self.name().value]
        if self.at(","):
            self.next()
            names.append(self.name().value)
        if self.name().value != "in":
            self.fail("expected 'in'")
        source = self.expr()
        self.take(":")
        key, value, group = None, self.expr(), False
        if is_map:
            self.take("=>")
            key, value = value, self.expr()
            if self.at("..."):
                self.next()
                group = True
        test = None
        if self.peek().kind == "name" and self.peek().value == "if":
            self.next()
            test = self.expr()
        if not self.at(end):
            self.fail(f"expected {end!r}")
        return For(tuple(names), source, key, value, test, group)


def parse(text: str, file: str = "") -> Body:
    try:
        return Parser(Lexer(text).tokens(), file).body(top=True)
    except HclError as e:
        raise HclError(e.message, e.line, file) from None


def parse_files(files: dict[str, str]) -> Body:
    """One module: every .tf file read as if it were a single file."""
    whole = Body()
    for name in sorted(files):
        if name.endswith(".tf"):
            body = parse(files[name], name)
            if body.attrs:
                first = next(iter(body.attrs))
                raise HclError(f"{first} is outside any block", body.lines[first], name)
            whole.blocks += body.blocks
    return whole


def children(node):
    """Every expression directly below this one."""
    if isinstance(node, (Lit, Var, NotSupported)) or node is None:
        return
    for name in node.__dataclass_fields__:
        yield from _nodes(getattr(node, name))


def _nodes(value):
    if hasattr(value, "__dataclass_fields__"):
        yield value
    elif isinstance(value, tuple):
        for item in value:
            yield from _nodes(item)


def walk(node):
    yield node
    for child in children(node):
        yield from walk(child)


def references(node, bound: frozenset = frozenset()):
    """Every `root.name` below this node whose root is not the variable of a for expression around it."""
    if isinstance(node, For):
        yield from references(node.source, bound)
        inside = bound | set(node.names)
        for part in (node.key, node.value, node.test):
            for child in _nodes(part):
                yield from references(child, inside)
        return
    if isinstance(node, Attr):
        if isinstance(node.of, Var) and node.of.name not in bound:
            yield node.of.name, node.name
        elif isinstance(node.of, Attr) and node.of.of == Var("data"):
            yield "data", f"{node.of.name}.{node.name}"
            return
    for child in children(node):
        yield from references(child, bound)


def body_expressions(body: Body):
    yield from body.attrs.values()
    for block in body.blocks:
        yield from body_expressions(block.body)
