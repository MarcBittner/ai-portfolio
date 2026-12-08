"""Parser for a SpiceDB-style schema: definitions, relations (with typed subjects, usersets,
wildcards and `with expiration`) and permission expressions (+ union, & intersection, - exclusion, -> arrow)."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

TOKEN = re.compile(r"\s*(->|[()+&-]|[A-Za-z_][A-Za-z0-9_]*)")


@dataclass(frozen=True)
class SubjectType:
    type: str
    relation: str | None = None
    wildcard: bool = False
    expiring: bool = False


@dataclass
class Relation:
    name: str
    allowed: list[SubjectType]
    line: str


@dataclass
class Permission:
    name: str
    expr: tuple
    text: str


@dataclass
class Definition:
    name: str
    public: bool = False
    relations: dict[str, Relation] = field(default_factory=dict)
    permissions: dict[str, Permission] = field(default_factory=dict)


class SchemaError(ValueError):
    pass


def _tokens(text: str) -> list[str]:
    out, pos, text = [], 0, text.strip()
    while pos < len(text):
        m = TOKEN.match(text, pos)
        if not m:
            raise SchemaError(f"cannot parse expression near {text[pos : pos + 12]!r}")
        out.append(m.group(1))
        pos = m.end()
    return out


def parse_expr(text: str) -> tuple:
    toks = _tokens(text)
    i = 0

    def atom() -> tuple:
        nonlocal i
        if i >= len(toks):
            raise SchemaError("expression ends early")
        t = toks[i]
        i += 1
        if t == "(":
            node = chain()
            if i >= len(toks) or toks[i] != ")":
                raise SchemaError("missing )")
            i += 1
            return node
        if not re.match(r"[A-Za-z_]", t):
            raise SchemaError(f"unexpected {t!r}")
        if i < len(toks) and toks[i] == "->":
            target = toks[i + 1] if i + 1 < len(toks) else ""
            if not re.match(r"[A-Za-z_]", target):
                raise SchemaError("arrow needs a target name")
            i += 2
            return ("arrow", t, target)
        return ("ref", t)

    def chain() -> tuple:
        nonlocal i
        node = atom()
        while i < len(toks) and toks[i] in "+&-" and toks[i] != "->":
            op = toks[i]
            i += 1
            node = (op, node, atom())
        return node

    node = chain()
    if i != len(toks):
        raise SchemaError(f"unexpected {toks[i]!r}")
    return node


def _subject(raw: str) -> SubjectType:
    raw = raw.strip()
    expiring = raw.endswith("with expiration")
    raw = raw.removesuffix("with expiration").strip()
    if raw.endswith(":*"):
        return SubjectType(raw[:-2], wildcard=True, expiring=expiring)
    if "#" in raw:
        t, r = raw.split("#", 1)
        return SubjectType(t, relation=r, expiring=expiring)
    return SubjectType(raw, expiring=expiring)


def parse_schema(text: str) -> dict[str, Definition]:
    defs: dict[str, Definition] = {}
    cur: Definition | None = None
    public = False
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        if line.startswith("//"):
            public = public or "@public" in line
            continue
        m = re.match(r"definition\s+(\w+)\s*\{(\s*\})?$", line)
        if m:
            cur = Definition(m.group(1), public=public)
            defs[cur.name] = cur
            public = False
            if m.group(2):
                cur = None
            continue
        if line == "}":
            cur = None
            continue
        if cur is None:
            raise SchemaError(f"statement outside a definition: {line}")
        m = re.match(r"relation\s+(\w+)\s*:\s*(.+)$", line)
        if m:
            allowed = [_subject(p) for p in m.group(2).split("|")]
            cur.relations[m.group(1)] = Relation(m.group(1), allowed, line)
            continue
        m = re.match(r"permission\s+(\w+)\s*=\s*(.+)$", line)
        if m:
            cur.permissions[m.group(1)] = Permission(m.group(1), parse_expr(m.group(2)), line)
            continue
        raise SchemaError(f"cannot parse line: {line}")
    return defs


def refs(expr: tuple) -> list[tuple]:
    """Every leaf (ref or arrow) of an expression, with the operator context it sits in."""
    if expr[0] in ("ref", "arrow"):
        return [expr]
    return refs(expr[1]) + refs(expr[2])


def excludes(expr: tuple) -> list[tuple]:
    out: list[tuple] = []
    if expr[0] in ("ref", "arrow"):
        return out
    out += excludes(expr[1]) + excludes(expr[2])
    if expr[0] == "-":
        out += refs(expr[2])
    return out
