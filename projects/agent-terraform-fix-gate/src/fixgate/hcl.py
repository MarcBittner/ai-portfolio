"""Parser for the Terraform subset the demo accepts: resource blocks, nested blocks, literal and reference values."""

from __future__ import annotations

import json
import re

TOKEN = re.compile(r'\s+|#[^\n]*|//[^\n]*|(?P<str>"(?:[^"\\]|\\.)*")|(?P<punct>[{}\[\]=,])|(?P<word>[^\s{}\[\]=,"#]+)')


class BadHCL(Exception):
    pass


def _tokens(text: str) -> list[str]:
    out, pos = [], 0
    while pos < len(text):
        m = TOKEN.match(text, pos)
        if not m:
            raise BadHCL(f"cannot read the text near: {text[pos:pos + 30]!r}")
        if m.lastgroup:
            out.append(m.group(m.lastgroup))
        pos = m.end()
    return out


def parse(text: str) -> list[dict]:
    t = _tokens(text)
    i = 0

    def take() -> str:
        nonlocal i
        if i >= len(t):
            raise BadHCL("the file ends in the middle of a block")
        i += 1
        return t[i - 1]

    def string(tok: str) -> str:
        if not tok.startswith('"'):
            raise BadHCL(f"expected a quoted name, got {tok!r}")
        try:
            return json.loads(tok)
        except ValueError as exc:
            raise BadHCL(f"bad string {tok}") from exc

    def value(depth: int):
        tok = take()
        if tok == "[":
            items = []
            while (tok := take()) != "]":
                if tok == ",":
                    continue
                nonlocal i
                i -= 1
                items.append(value(depth + 1))
            return items
        if tok == "{":
            return body(depth + 1)[0]
        if tok.startswith('"'):
            return string(tok)
        if tok in ("true", "false"):
            return tok == "true"
        if tok in "}]=,":
            raise BadHCL(f"expected a value, got {tok!r}")
        return int(tok) if tok.isdigit() else tok

    def body(depth: int) -> tuple[dict, dict]:
        if depth > 6:
            raise BadHCL("blocks nested too deeply")
        attrs: dict = {}
        blocks: dict = {}
        while (key := take()) != "}":
            if key == ",":
                continue
            nxt = take()
            if nxt == "=":
                attrs[key] = value(depth)
            elif nxt == "{":
                inner, sub = body(depth + 1)
                blocks.setdefault(key, []).append({**inner, **sub})
            else:
                raise BadHCL(f"expected '=' or '{{' after {key!r}")
        return attrs, blocks

    resources = []
    while i < len(t):
        kw = take()
        if kw != "resource":
            raise BadHCL(f"only resource blocks are accepted, found {kw!r}")
        rtype, name = string(take()), string(take())
        if take() != "{":
            raise BadHCL("expected '{' after the resource name")
        attrs, blocks = body(0)
        resources.append({"type": rtype, "name": name, "args": {**attrs, **blocks}})
    if not resources:
        raise BadHCL("no resource blocks found")
    return resources
