"""Parser for the Terraform subset the checks read: blocks, attributes, lists, maps, calls."""

from __future__ import annotations

import re
from dataclasses import dataclass, field


class HclError(ValueError):
    pass


TOKEN = re.compile(
    r"""(?P<ws>[ \t\r]+|\#[^\n]*|//[^\n]*|/\*.*?\*/)
      |(?P<nl>\n)
      |(?P<heredoc><<-?(?P<tag>\w+)\n.*?\n[ \t]*(?P=tag))
      |(?P<string>"(?:\\.|[^"\\\n])*")
      |(?P<number>-?\d+(?:\.\d+)?)
      |(?P<name>[A-Za-z_][\w\-]*(?:\.[\w\-*]+|\[[^\]\n]*\])*)
      |(?P<punct>[{}\[\]()=,:?!<>+\-*/%&|.])""",
    re.S | re.X,
)
MAX_DEPTH = 20


class Ref(str):
    """An unquoted expression such as aws_iam_role.app.arn."""


@dataclass
class Block:
    type: str
    labels: list[str]
    attrs: dict = field(default_factory=dict)
    blocks: list[Block] = field(default_factory=list)
    file: str = ""
    line: int = 0

    def child(self, type_: str) -> Block | None:
        return next((b for b in self.blocks if b.type == type_), None)

    def children(self, type_: str) -> list[Block]:
        return [b for b in self.blocks if b.type == type_]


def _tokens(text: str) -> list[tuple[str, str, int]]:
    out, pos, line = [], 0, 1
    while pos < len(text):
        m = TOKEN.match(text, pos)
        if not m:
            raise HclError(f"line {line}: cannot read {text[pos:pos + 20]!r}")
        kind = "heredoc" if m.group("heredoc") else m.lastgroup
        if kind != "ws":
            out.append((kind, m.group(), line))
        line += m.group().count("\n")
        pos = m.end()
    out.append(("eof", "", line))
    return out


class _Parser:
    def __init__(self, text: str):
        self.t = _tokens(text)
        self.i = 0
        self.depth = 0

    def peek(self, skip_nl: bool = True):
        if skip_nl:
            while self.t[self.i][0] == "nl":
                self.i += 1
        return self.t[self.i]

    def next(self, skip_nl: bool = True):
        tok = self.peek(skip_nl)
        if tok[0] != "eof":
            self.i += 1
        return tok

    def body(self, block: Block, top: bool = False) -> None:
        while True:
            kind, val, line = self.next()
            if kind == "eof":
                if not top:
                    raise HclError(f"line {line}: block {block.type!r} is not closed")
                return
            if val == "}" and not top:
                return
            if kind not in ("name", "string"):
                raise HclError(f"line {line}: expected a name, got {val!r}")
            if self.peek()[1] == "=":
                self.next()
                block.attrs[val.strip('"')] = self.value()
                continue
            labels = []
            while self.peek()[0] in ("string", "name"):
                labels.append(self.next()[1].strip('"'))
            if self.next()[1] != "{":
                raise HclError(f"line {line}: expected '{{' after {val!r}")
            self.enter(line)
            sub = Block(val, labels, line=line, file=block.file)
            self.body(sub)
            self.depth -= 1
            block.blocks.append(sub)

    def enter(self, line: int) -> None:
        self.depth += 1
        if self.depth > MAX_DEPTH:
            raise HclError(f"line {line}: nested too deeply")

    def value(self):
        kind, val, line = self.next()
        if kind == "string":
            return val[1:-1].replace('\\"', '"')
        if kind == "heredoc":
            return "\n".join(val.split("\n")[1:-1])
        if kind == "number":
            return float(val) if "." in val else int(val)
        if val in ("[", "{"):
            self.enter(line)
            out = self.collection(val)
            self.depth -= 1
            return out
        if kind == "name":
            if val in ("true", "false"):
                return val == "true"
            if self.peek(False)[1] == "(":
                self.next()
                self.enter(line)
                args = []
                while self.peek()[1] != ")":
                    args.append(self.value())
                    if self.peek()[1] == ",":
                        self.next()
                self.next()
                self.depth -= 1
                return args[0] if val == "jsonencode" and args else Ref(f"{val}({', '.join(map(str, args))})")
            return Ref(val)
        raise HclError(f"line {line}: unsupported expression at {val!r}")

    def collection(self, opening: str):
        closing = "]" if opening == "[" else "}"
        items: list = []
        mapping: dict = {}
        while self.peek()[1] != closing:
            if self.peek()[0] == "eof":
                raise HclError(f"line {self.peek()[2]}: missing {closing!r}")
            if opening == "[":
                items.append(self.value())
            else:
                key = self.next()[1].strip('"')
                if self.next()[1] not in ("=", ":"):
                    raise HclError(f"line {self.peek()[2]}: expected '=' after {key!r}")
                mapping[key] = self.value()
            if self.peek()[1] == ",":
                self.next()
        self.next()
        return items if opening == "[" else mapping


def parse(text: str, filename: str) -> list[Block]:
    root = Block("root", [], file=filename)
    _Parser(text).body(root, top=True)
    return root.blocks
