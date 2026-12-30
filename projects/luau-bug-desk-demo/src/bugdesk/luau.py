import re

SKIP = re.compile(
    r"--\[(=*)\[.*?(?:\]\1\]|\Z)|--[^\n]*|\[(=*)\[.*?(?:\]\2\]|\Z)"
    r"|\"(?:\\.|[^\"\\\n])*\"|'(?:\\.|[^'\\\n])*'|`(?:\\.|[^`\\])*`",
    re.DOTALL,
)
WORD = re.compile(r"(?<![\w.:])(function|if|do|repeat|end|until)(?!\w)")
EXPRESSION = re.compile(r"(?:[=(,{+\-*/<>]|\b(?:return|and|or|not))\s*$")


def blank(source: str) -> str:
    """Comments and string contents become spaces; offsets and line numbers stay."""

    def cover(m: re.Match) -> str:
        t = m.group()
        if t[0] in "\"'`":
            return t[0] + re.sub(r"[^\n]", " ", t[1:-1]) + t[-1]
        return re.sub(r"[^\n]", " ", t)

    return SKIP.sub(cover, source)


def blocks(code: str) -> list[tuple[str, int, int]]:
    """(opening word, start, end) for every block; an unclosed block runs to the end."""
    open_, out = [], []
    for m in WORD.finditer(code):
        word = m.group(1)
        if word in ("end", "until"):
            if open_:
                kind, start = open_.pop()
                out.append((kind, start, m.end()))
        elif not (word == "if" and EXPRESSION.search(code, max(0, m.start() - 12), m.start())):
            open_.append((word, m.start()))
    return out + [(kind, start, len(code)) for kind, start in open_]


def line_of(code: str, at: int) -> int:
    return code.count("\n", 0, at) + 1
