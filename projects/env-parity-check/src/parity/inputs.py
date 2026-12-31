"""Reads the part of HCL that Terragrunt inputs use: `key = value`, maps and lists."""

from __future__ import annotations

import re

TOKEN = re.compile(r'(?P<skip>[ \t\r]+|(?:#|//)[^\n]*|/\*.*?\*/)|(?P<nl>\n)|(?P<str>"(?:\\.|[^"\\\n])*")|(?P<punct>[={}\[\],:])|(?P<word>[^\s={}\[\],:"#]+)', re.S)
MAX_CHARS = 20_000
MAX_DEPTH = 6


class InputError(ValueError):
    pass


def _tokens(text: str, env: str):
    pos, line = 0, 1
    while pos < len(text):
        m = TOKEN.match(text, pos)
        if not m:
            raise InputError(f"{env}: line {line}: text in quotes is not closed")
        if m.lastgroup not in ("skip", "nl"):
            yield m.lastgroup, m.group(), line
        line += m.group().count("\n")
        pos = m.end()
    yield "end", "", line


def parse(text: str, env: str) -> dict[str, str]:
    """Returns dotted key -> value as written, without the quotes."""
    if len(text) > MAX_CHARS:
        raise InputError(f"{env}: longer than the {MAX_CHARS} characters this demo reads")
    toks = list(_tokens(text, env))
    i = 0
    out: dict[str, str] = {}

    def fail(line: int, what: str):
        raise InputError(f"{env}: line {line}: {what}")

    def block(prefix: str, depth: int, closer: str) -> None:
        nonlocal i
        while True:
            kind, word, line = toks[i]
            if word == closer and kind in ("punct", "end"):
                i += 1
                return
            if word == ",":
                i += 1
                continue
            if kind == "end":
                fail(line, "a { is not closed")
            if kind not in ("word", "str"):
                fail(line, f"expected a setting name, found {word!r}")
            key = prefix + word.strip('"')
            i += 1
            if toks[i][1] == "{" and not prefix:
                i += 1
                block("" if key == "inputs" else key + ".", depth + 1, "}")
                continue
            if toks[i][1] not in ("=", ":"):
                fail(line, f"expected = after {key}")
            i += 1
            value(key, depth, line)

    def value(key: str, depth: int, line: int) -> None:
        nonlocal i
        if depth > MAX_DEPTH:
            fail(line, "nested too deeply")
        kind, word, here = toks[i]
        i += 1
        if word == "{":
            block("" if key == "inputs" else key + ".", depth + 1, "}")
        elif word == "[":
            items = []
            while toks[i][1] != "]":
                if toks[i][0] in ("word", "str"):
                    items.append(toks[i][1].strip('"'))
                elif toks[i][1] != ",":
                    fail(toks[i][2], f"{key}: this demo reads lists of plain values only")
                i += 1
            i += 1
            out[key] = "[" + ", ".join(items) + "]"
        elif kind in ("word", "str"):
            out[key] = word[1:-1] if kind == "str" else word
        else:
            fail(here, f"{key} has no value")

    block("", 0, "")
    if not out:
        raise InputError(f"{env}: no settings found")
    return out
