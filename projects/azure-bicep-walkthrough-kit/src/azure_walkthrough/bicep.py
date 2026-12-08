"""Small Bicep reader: resources, params, vars, nested objects and arrays, with line numbers.
Expressions it cannot evaluate stay as Expr(text); simple param/var references are resolved."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

TOKEN = re.compile(
    r"""(?P<ws>[ \t\r]+)|(?P<nl>\n)|(?P<cmt>//[^\n]*|/\*.*?\*/)|(?P<str>'(?:\\.|[^'\\])*')|"""
    r"""(?P<num>-?\d+(?:\.\d+)?)|(?P<id>[A-Za-z_][\w.]*)|(?P<p>[{}\[\]():=,?!<>+*/.-]+)""",
    re.S,
)


@dataclass
class Expr:
    text: str

    def __str__(self) -> str:
        return self.text


@dataclass
class Resource:
    sym: str
    type: str
    api: str
    line: int
    body: dict[str, Any]
    existing: bool = False

    def get(self, path: str, default: Any = None) -> Any:
        cur: Any = self.body
        for part in path.split("."):
            if not isinstance(cur, dict) or part not in cur:
                return default
            cur = cur[part]
        return cur

    def line_of(self, path: str) -> int:
        cur: Any = self.body
        line = self.line
        for part in path.split("."):
            if not isinstance(cur, dict) or part not in cur:
                break
            line = cur.get("_lines", {}).get(part, line)
            cur = cur[part]
        return line

    @property
    def name(self) -> str:
        n = self.body.get("name")
        return str(n) if n is not None else self.sym


@dataclass
class Template:
    resources: list[Resource] = field(default_factory=list)
    params: dict[str, Any] = field(default_factory=dict)
    scope: str = "resourceGroup"

    def by_sym(self, sym: str) -> Resource | None:
        return next((r for r in self.resources if r.sym == sym), None)

    def of_type(self, *types: str) -> list[Resource]:
        return [r for r in self.resources if r.type.lower() in {t.lower() for t in types}]


class BicepError(ValueError):
    pass


def tokenize(src: str) -> list[tuple[str, str, int]]:
    out, pos, line = [], 0, 1
    while pos < len(src):
        m = TOKEN.match(src, pos)
        if not m:
            raise BicepError(f"line {line}: unexpected character {src[pos]!r}")
        kind, text = m.lastgroup or "", m.group()
        if kind == "p":
            for ch in text:
                out.append(("p", ch, line))
        elif kind == "nl":
            out.append(("nl", "\n", line))
        elif kind not in ("ws", "cmt"):
            out.append((kind, text, line))
        line += text.count("\n")
        pos = m.end()
    out.append(("eof", "", line))
    return out


class _Parser:
    def __init__(self, toks: list[tuple[str, str, int]]):
        self.t, self.i = toks, 0

    def peek(self) -> tuple[str, str, int]:
        return self.t[self.i]

    def next(self) -> tuple[str, str, int]:
        tok = self.t[self.i]
        self.i += 1
        return tok

    def skip_nl(self) -> None:
        while self.peek()[0] == "nl":
            self.i += 1

    def expect(self, ch: str) -> int:
        k, v, ln = self.next()
        if k != "p" or v != ch:
            raise BicepError(f"line {ln}: expected {ch!r}, found {v!r}")
        return ln

    def value(self) -> Any:
        k, v, _ = self.peek()
        if k == "p" and v == "{":
            return self.obj()
        if k == "p" and v == "[":
            return self.arr()
        return self.expr()

    def expr(self) -> Any:
        toks: list[tuple[str, str, int]] = []
        depth = 0
        while True:
            k, v, ln = self.peek()
            if k == "eof" or (depth == 0 and (k == "nl" or (k == "p" and v in ",}]"))):
                break
            if k == "p" and v in "([":
                depth += 1
            elif k == "p" and v in ")]":
                depth -= 1
            elif k == "p" and v == "{":
                depth += 1
            elif k == "p" and v == "}":
                depth -= 1
            toks.append(self.next())
        if not toks:
            raise BicepError(f"line {self.peek()[2]}: missing value")
        if len(toks) == 1:
            k, v, _ = toks[0]
            if k == "str":
                return v[1:-1].replace("\\'", "'")
            if k == "num":
                return float(v) if "." in v else int(v)
            if v in ("true", "false"):
                return v == "true"
            if v == "null":
                return None
        return Expr(" ".join(v for _, v, _ in toks))

    def obj(self) -> dict[str, Any]:
        self.expect("{")
        out: dict[str, Any] = {}
        lines: dict[str, int] = {}
        while True:
            self.skip_nl()
            k, v, ln = self.peek()
            if k == "p" and v == "}":
                self.next()
                break
            if k == "p" and v == ",":
                self.next()
                continue
            if k == "eof":
                raise BicepError("unterminated object")
            self.next()
            key = v[1:-1] if k == "str" else v
            self.expect(":")
            out[key] = self.value()
            lines[key] = ln
        out["_lines"] = lines
        return out

    def arr(self) -> list[Any]:
        self.expect("[")
        out: list[Any] = []
        while True:
            self.skip_nl()
            k, v, _ = self.peek()
            if k == "p" and v == "]":
                self.next()
                return out
            if k == "p" and v == ",":
                self.next()
                continue
            if k == "eof":
                raise BicepError("unterminated array")
            out.append(self.value())

    def rest_of_line(self) -> str:
        parts, depth = [], 0
        while True:
            k, v, _ = self.peek()
            if k == "eof" or (k == "nl" and depth == 0):
                break
            depth += (v in "{[(") - (v in "}])") if k == "p" else 0
            parts.append(v)
            self.next()
        return " ".join(parts)


def _subst(val: Any, params: dict[str, Any]) -> Any:
    if isinstance(val, dict):
        return {k: v if k == "_lines" else _subst(v, params) for k, v in val.items()}
    if isinstance(val, list):
        return [_subst(v, params) for v in val]
    if isinstance(val, Expr) and val.text in params:
        return params[val.text]
    if isinstance(val, str) and "${" in val:
        return re.sub(r"\$\{(\w+)\}", lambda m: str(params.get(m.group(1), m.group(0))), val)
    return val


def parse(src: str) -> Template:
    p = _Parser(tokenize(src))
    tpl = Template()
    raw: list[Resource] = []
    while True:
        p.skip_nl()
        k, v, ln = p.next()
        if k == "eof":
            break
        if k != "id":
            raise BicepError(f"line {ln}: unexpected {v!r}")
        if v == "targetScope":
            p.expect("=")
            tpl.scope = str(p.value())
        elif v == "param":
            name = p.next()[1]
            while p.peek()[0] == "id" and p.peek()[1] != "=":
                p.next()
            if p.peek()[1] == "=":
                p.next()
                tpl.params[name] = p.value()
            else:
                p.rest_of_line()
        elif v == "var":
            name = p.next()[1]
            p.expect("=")
            tpl.params[name] = p.value()
        elif v == "resource":
            sym = p.next()[1]
            tk, tv, _ = p.next()
            if tk != "str":
                raise BicepError(f"line {ln}: resource type must be a string")
            typ, _, api = tv[1:-1].partition("@")
            existing = p.peek()[1] == "existing"
            if existing:
                p.next()
            p.expect("=")
            body = p.value()
            if not isinstance(body, dict):
                raise BicepError(f"line {ln}: resource body must be an object")
            raw.append(Resource(sym, typ, api, ln, body, existing))
        else:
            p.rest_of_line()
            if p.peek()[1] == "{":
                p.value()
    tpl.params = {k: _subst(v, tpl.params) for k, v in tpl.params.items() if not isinstance(v, Expr)}
    tpl.resources = [Resource(r.sym, r.type, r.api, r.line, _subst(r.body, tpl.params), r.existing)
                     for r in raw]
    return tpl
