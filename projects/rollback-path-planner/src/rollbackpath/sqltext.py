"""Splits MySQL text into statements and tokens."""
import re
from dataclasses import dataclass, field

TOKEN = re.compile(r"""
    (?P<space>\s+)
  | (?P<exec>/\*!\d*)
  | (?P<comment>/\*.*?\*/ | --(?=[\s]|$)[^\n]* | \#[^\n]*)
  | (?P<execend>\*/)
  | (?P<str>'(?:[^'\\]|\\.|'')*' | "(?:[^"\\]|\\.|"")*")
  | (?P<quoted>`(?:[^`]|``)+`)
  | (?P<num>\d+(?:\.\d+)?(?:[eE][+-]?\d+)?(?![\w$]))
  | (?P<var>@@?[\w.$]+)
  | (?P<param>\? | %s | :[A-Za-z_]\w* | \$\d+)
  | (?P<id>[A-Za-z_\d$\u0080-\uffff][\w$]*)
  | (?P<op><=> | ->> | -> | <> | != | <= | >= | := | \|\| | && | << | >> | [-+*/%=<>!~^&|(),.;{}\[\]:])
""", re.VERBOSE | re.DOTALL)
TAG = re.compile(r"(\w+)='((?:[^'\\]|\\.)*)'")


class SqlError(Exception):
    """What the server would answer."""

    def __init__(self, code: int, message: str):
        super().__init__(message)
        self.code, self.message = code, message


class NotRead(Exception):
    """SQL this reader does not understand. It is reported, never passed as fine."""


@dataclass(frozen=True)
class Token:
    kind: str
    text: str

    def word(self, *words: str) -> bool:
        return self.kind == "id" and self.text.upper() in words

    def op(self, text: str) -> bool:
        return self.kind == "op" and self.text == text

    @property
    def name(self) -> str | None:
        return self.text if self.kind in ("id", "quoted") else None


@dataclass
class Statement:
    text: str
    line: int
    tokens: list[Token]
    tags: dict[str, str] = field(default_factory=dict)
    unreadable: str = ""


def statements(text: str) -> list[Statement]:
    out: list[Statement] = []
    tokens: list[Token] = []
    tags: dict[str, str] = {}
    bad, pos, start = "", 0, None
    line, counted = 1, 0

    def close(end: int) -> None:
        nonlocal tokens, tags, bad, start, line, counted
        if tokens or bad:
            line, counted = line + text.count("\n", counted, start), start
            out.append(Statement(text[start:end].strip(), line, tokens, tags, bad))
        tokens, tags, bad, start = [], {}, "", None

    while pos < len(text):
        m = TOKEN.match(text, pos)
        if not m:
            bad = bad or f"cannot read the character {text[pos]!r}"
            start = pos if start is None else start
            pos += 1
            continue
        kind, value = m.lastgroup, m.group()
        if kind == "comment":
            # sqlcommenter format: /*route='POST /x',flag='y'*/
            tags.update(TAG.findall(value))
        elif kind == "op" and value == ";":
            close(m.start())
        elif kind not in ("space", "exec", "execend"):
            start = m.start() if start is None else start
            if kind == "quoted":
                value = value[1:-1].replace("``", "`")
            tokens.append(Token(kind, value))
        pos = m.end()
    close(len(text))
    return out


def literal(token: Token) -> str:
    q = token.text[0]
    return re.sub(r"\\(.)", r"\1", token.text[1:-1].replace(q + q, q))


def closing(tokens: list[Token], i: int) -> int:
    """Index of the bracket that closes the one at i."""
    depth = 0
    for j in range(i, len(tokens)):
        if tokens[j].op("("):
            depth += 1
        elif tokens[j].op(")"):
            depth -= 1
            if depth == 0:
                return j
    raise NotRead("a bracket is not closed")


def split(tokens: list[Token], sep: str = ",") -> list[list[Token]]:
    """Parts between separators that are outside every bracket."""
    parts: list[list[Token]] = [[]]
    depth = 0
    for t in tokens:
        if t.op("("):
            depth += 1
        elif t.op(")"):
            depth -= 1
        if depth == 0 and t.op(sep):
            parts.append([])
        else:
            parts[-1].append(t)
    return parts
