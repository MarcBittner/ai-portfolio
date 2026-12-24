"""Reads the shape of a Jenkinsfile: statements, their strings and their { } blocks. It does not run Groovy."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from .errors import ReadError
from .yamlpos import Text

MOST_DEPTH = 60


@dataclass
class Body:
    line: int
    end: int
    statements: list[Statement]


@dataclass
class Statement:
    line: int
    texts: list[str] = field(default_factory=list)  # what stands before, between and after the blocks
    bodies: list[Body] = field(default_factory=list)

    @property
    def head(self) -> str:
        return self.texts[0].strip()

    @property
    def name(self) -> str:
        found = re.match(r"(?:def\s+|String\s+|int\s+)?(?:(\w+)\s*=(?!=)\s*)?([\w.]+)", self.head)
        return found.group(2) if found else ""

    @property
    def target(self) -> str | None:
        found = re.match(r"(?:def\s+|String\s+|int\s+)?(\w+)\s*=(?!=)", self.head)
        return found.group(1) if found else None


class _Reader:
    def __init__(self, text: str):
        self.text, self.at, self.line, self.depth = text, 0, 1, 0

    def fail(self, what: str, line: int | None = None) -> ReadError:
        return ReadError(f"Cannot read the Jenkinsfile: {what}.", line or self.line)

    def move(self, to: int) -> str:
        piece = self.text[self.at : to]
        self.line += piece.count("\n")
        self.at = to
        return piece

    def comment(self) -> bool:
        text = self.text
        if text.startswith("//", self.at) or (text.startswith("#!", self.at) and self.at == 0):
            stop = text.find("\n", self.at)
            self.move(len(text) if stop < 0 else stop)
            return True
        if text.startswith("/*", self.at):
            stop = text.find("*/", self.at + 2)
            if stop < 0:
                raise self.fail("a comment is never closed")
            self.move(stop + 2)
            return True
        return False

    def string(self) -> str:
        text, start = self.text, self.line
        quote = text[self.at]
        mark = quote * 3 if text.startswith(quote * 3, self.at) else quote
        at = self.at + len(mark)
        while at < len(text):
            if text[at] == "\\":
                at += 2
            elif text.startswith(mark, at):
                return self.move(at + len(mark))
            elif text[at] == "\n" and len(mark) == 1:
                break
            else:
                at += 1
        raise self.fail("a string is never closed", start)

    def statements(self, inside: bool) -> list[Statement]:
        found = []
        while True:
            while self.at < len(self.text) and (self.text[self.at].isspace() or self.text[self.at] == ";"):
                self.move(self.at + 1)
            if self.at >= len(self.text):
                if inside:
                    raise self.fail("a { is never closed")
                return found
            if self.comment():
                continue
            if self.text[self.at] == "}":
                if not inside:
                    raise self.fail("a } has no {")
                return found
            found.append(self.statement())

    def statement(self) -> Statement:
        text, found, piece, brackets = self.text, Statement(self.line), [], 0
        while self.at < len(text):
            char = text[self.at]
            if self.comment():
                continue
            if char in "'\"":
                piece.append(self.string())
            elif char == "{":
                if self.depth >= MOST_DEPTH:
                    raise self.fail("blocks are nested too deeply")
                line = self.line
                self.move(self.at + 1)
                arrow = re.compile(r"\s*(?:\w+\s*(?:,\s*\w+\s*)*)?->").match(text, self.at)
                if arrow:
                    self.move(arrow.end())
                self.depth += 1
                inner = self.statements(True)
                self.depth -= 1
                found.texts.append("".join(piece))
                found.bodies.append(Body(line, self.line, inner))
                piece = []
                self.move(self.at + 1)
                after = re.compile(r"\s*(?:else|catch|finally)\b").match(text, self.at)
                if after:
                    self.move(after.start())
                    while text[self.at].isspace():
                        self.move(self.at + 1)
            elif char == "}":
                break
            elif char == "\n" and not brackets:
                ahead = re.compile(r"\s*\??\.\w").match(text, self.at)
                if ahead or re.search(r"[,=&|+:?]\s*$", "".join(piece)):
                    piece.append(self.move(self.at + 1))
                    continue
                break
            elif char == ";" and not brackets:
                break
            else:
                brackets += (char in "([") - (char in ")]")
                piece.append(self.move(self.at + 1))
        if brackets > 0:
            raise self.fail("a bracket is never closed", found.line)
        found.texts.append("".join(piece))
        return found


def parse(text: str) -> list[Statement]:
    return _Reader(text).statements(False)


STRING = re.compile(r"'''(.*?)'''|\"\"\"(.*?)\"\"\"|'((?:[^'\\]|\\.)*)'|\"((?:[^\"\\]|\\.)*)\"", re.S)


def value(source: str, line: int):
    """A string as Text with its line, or the bare source."""
    lead = len(source) - len(source.lstrip())
    line += source[:lead].count("\n")
    source = source.strip()
    found = STRING.fullmatch(source)
    if not found:
        return {"true": True, "false": False}.get(source, source)
    text = Text(re.sub(r"\\([\"'\\$])", r"\1", next(g for g in found.groups() if g is not None)))
    text.line, text.literal = line, True
    return text


def arguments(statement: Statement) -> tuple[list, dict]:
    """The arguments of a step call: plain ones and named ones."""
    head = statement.texts[0]
    found = re.match(r"\s*(?:def\s+|String\s+|int\s+)?(?:\w+\s*=(?!=)\s*)?[\w.]+", head)
    if not found:
        return [], {}
    rest, line = head[found.end() :], statement.line + head[: found.end()].count("\n")
    start = re.match(r"\s*\(", rest)
    if start:
        line += rest[: start.end()].count("\n")
        rest = rest[start.end() :].rstrip()
        rest = rest[:-1] if rest.endswith(")") else rest
    plain, named = [], {}
    for piece, offset in _split(rest):
        key = re.match(r"\s*(\w+)\s*:(?!:)", piece)
        at = line + rest[:offset].count("\n")
        if key:
            named[key.group(1)] = value(piece[key.end() :], at + piece[: key.end()].count("\n"))
        elif piece.strip():
            plain.append(value(piece, at))
    return plain, named


def _split(text: str) -> list[tuple[str, int]]:
    found, start, at, depth = [], 0, 0, 0
    while at < len(text):
        string = STRING.match(text, at)
        if string:
            at = string.end()
            continue
        if text[at] in "([":
            depth += 1
        elif text[at] in ")]":
            depth -= 1
        elif text[at] == "," and not depth:
            found.append((text[start:at], start))
            start = at + 1
        at += 1
    return [*found, (text[start:], start)]
