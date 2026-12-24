"""Conditions of the four systems. One reader for all: a op b, f(x), $NAME, /pattern/ and dotted names."""

from __future__ import annotations

import re
from dataclasses import dataclass
from fnmatch import fnmatchcase

from .errors import ReadError
from .model import both, either, negate


class _Unknown:
    def __repr__(self) -> str:
        return "unknown"


UNKNOWN = _Unknown()
TOKEN = re.compile(r"""\s*(?:
    (?P<text>'(?:[^'\\]|\\.|'')*'|"(?:[^"\\]|\\.)*")
  | (?P<number>\d+(?:\.\d+)?(?![\w.]))
  | (?P<op>&&|\|\||==~|=~|!~|==|!=|<=|>=|<|>|!|\(|\)|,|\[|\])
  | (?P<regex>/(?:[^/\\]|\\.)*/i?)
  | (?P<name>\$?\{?[A-Za-z_*][\w*-]*\}?(?:\??\.[A-Za-z_*][\w*-]*|\['[^']*'\]|\["[^"]*"\])*)
)""", re.X)  # fmt: skip


@dataclass(frozen=True)
class Node:
    kind: str  # text, number, regex, name, call, not, op
    value: object
    args: tuple = ()


def parse(source: str, line: int = 1) -> Node:
    tokens, at = [], 0
    source = source.strip()
    while at < len(source):
        found = TOKEN.match(source, at)
        if not found or found.end() == at:
            raise ReadError(f"Cannot read the condition `{source[:80]}`.", line)
        tokens.append((found.lastgroup, found.group(found.lastgroup)))
        at = found.end()
    reader = _Reader(tokens, source, line)
    node = reader.either()
    if reader.at != len(tokens):
        raise ReadError(f"Cannot read the condition `{source[:80]}`.", line)
    return node


class _Reader:
    def __init__(self, tokens, source, line):
        self.tokens, self.source, self.line, self.at = tokens, source, line, 0

    def take(self, *values) -> str | None:
        if self.at < len(self.tokens) and self.tokens[self.at][0] == "op" and self.tokens[self.at][1] in values:
            self.at += 1
            return self.tokens[self.at - 1][1]
        return None

    def either(self) -> Node:
        node = self.both()
        while self.take("||"):
            node = Node("op", "||", (node, self.both()))
        return node

    def both(self) -> Node:
        node = self.compare()
        while self.take("&&"):
            node = Node("op", "&&", (node, self.compare()))
        return node

    def compare(self) -> Node:
        node = self.one()
        while op := self.take("==", "!=", "=~", "!~", "==~", "<", ">", "<=", ">="):
            node = Node("op", op, (node, self.one()))
        return node

    def one(self) -> Node:
        if self.take("!"):
            return Node("not", None, (self.one(),))
        if self.take("("):
            node = self.either()
            self.close(")")
            return node
        if self.at >= len(self.tokens):
            raise ReadError(f"The condition `{self.source[:80]}` ends too early.", self.line)
        kind, value = self.tokens[self.at]
        self.at += 1
        if kind == "text":
            return Node("text", re.sub(r"\\(.)", r"\1", value[1:-1]).replace("''", "'"))
        if kind == "number":
            return Node("number", float(value) if "." in value else int(value))
        if kind == "regex":
            return Node("regex", value)
        if kind == "name":
            path = re.sub(r"\[['\"]([^'\"]*)['\"]\]", r".\1", value).replace("?.", ".")
            path = path.replace("{", "").replace("}", "")
            if path in ("true", "false", "True", "False"):
                return Node("text", path.lower() == "true")
            if path in ("null", "None"):
                return Node("text", None)
            if self.take("("):
                args = []
                while not self.take(")"):
                    args.append(self.either())
                    if not self.take(","):
                        self.close(")")
                        break
                return Node("call", path, tuple(args))
            return Node("name", path)
        raise ReadError(f"Cannot read the condition `{self.source[:80]}`.", self.line)

    def close(self, value: str) -> None:
        if not self.take(value):
            raise ReadError(f"The condition `{self.source[:80]}` is missing a {value}", self.line)


def walk(node: Node):
    yield node
    for arg in node.args:
        yield from walk(arg)


def truth(value) -> bool | None:
    return None if value is UNKNOWN else bool(value)


def of(value: bool | None):
    return UNKNOWN if value is None else value


def pattern_match(value, pattern) -> bool | None:
    """A visitor's pattern on a short branch name. Patterns that can take forever are left unknown."""
    if value is UNKNOWN or pattern is UNKNOWN:
        return None
    pattern = str(pattern)
    flags = re.I if pattern.endswith("/i") else 0
    if pattern.startswith("/"):
        pattern = pattern[1 : pattern.rindex("/")] if pattern.rindex("/") else pattern[1:]
    if len(pattern) > 80 or len(re.findall(r"[*+{]", pattern)) > 3 or re.search(r"\)[*+{]", pattern):
        return None
    try:
        return re.search(pattern, str(value or "")[:60], flags) is not None
    except (re.error, RecursionError):
        return None


class Scope:
    """What names mean. Each system has its own."""

    loose = True  # compare text without regard to case and type

    def name(self, path: str):
        return UNKNOWN

    def call(self, path: str, args: list):
        return UNKNOWN

    def equal(self, a, b) -> bool | None:
        if a is UNKNOWN or b is UNKNOWN:
            return None
        if self.loose:
            return _plain(a) == _plain(b)
        return a == b

    def value(self, node: Node):
        if node.kind in ("text", "number", "regex"):
            return node.value
        if node.kind == "name":
            return self.name(node.value)
        if node.kind == "not":
            return of(negate(truth(self.value(node.args[0]))))
        if node.kind == "call":
            return self.call(node.value, [self.value(a) for a in node.args])
        op = node.value
        if op in ("&&", "||"):
            a, b = (truth(self.value(x)) for x in node.args)
            return of((both if op == "&&" else either)(a, b))
        a, b = (self.value(x) for x in node.args)
        if op in ("==", "!="):
            same = self.equal(a, b)
            return of(same if op == "==" else negate(same))
        if op in ("=~", "!~", "==~"):
            same = pattern_match(a, f"^(?:{b})$" if op == "==~" and b is not UNKNOWN else b)
            return of(negate(same) if op == "!~" else same)
        return UNKNOWN

    def test(self, node: Node) -> bool | None:
        return truth(self.value(node))


def _plain(value):
    if isinstance(value, bool):
        return str(value).lower()
    return "" if value is None else str(value).lower()


TEXT_CALLS = {
    "startswith": lambda a, b: a.startswith(b),
    "endswith": lambda a, b: a.endswith(b),
    "contains": lambda a, b: b in a,
}


def text_call(name: str, args: list):
    if len(args) != 2 or UNKNOWN in args:
        return UNKNOWN
    return TEXT_CALLS[name](_plain(args[0]), _plain(args[1]))


def glob(value: str, pattern: str, star_crosses: bool) -> bool:
    """Branch patterns. On some systems one star stops at a slash and two do not."""
    if star_crosses:
        return fnmatchcase(value, pattern)
    if "**" in pattern:
        return fnmatchcase(value, pattern.replace("**", "*"))
    return value.count("/") == pattern.count("/") and all(
        fnmatchcase(a, b) for a, b in zip(value.split("/"), pattern.split("/"), strict=True)
    )
