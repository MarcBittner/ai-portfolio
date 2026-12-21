import re
from dataclasses import dataclass, field

HEAD = re.compile(r'^\s*(variable|output|resource|data|module|provider|terraform|locals)\b((?:\s+"[^"]*")*)\s*\{')


@dataclass
class Block:
    kind: str
    labels: list[str]
    line: int
    end: int
    body: str
    attrs: dict[str, str] = field(default_factory=dict)
    children: list["Block"] = field(default_factory=list)

    @property
    def name(self) -> str:
        return self.labels[-1] if self.labels else self.kind


def _strip(line: str) -> str:
    out, q = [], False
    for i, ch in enumerate(line):
        if ch == '"' and (i == 0 or line[i - 1] != "\\"):
            q = not q
        if not q and (ch == "#" or line[i:i + 2] == "//"):
            break
        out.append(ch)
    return "".join(out)


def _delta(line: str) -> int:
    depth, q = 0, False
    for i, ch in enumerate(line):
        if ch == '"' and (i == 0 or line[i - 1] != "\\"):
            q = not q
        elif not q:
            depth += (ch in "{[(") - (ch in "}])")
    return depth


def _attrs(lines: list[str]) -> dict[str, str]:
    attrs: dict[str, str] = {}
    depth, cur = 0, None
    for raw in lines:
        line = _strip(raw)
        if depth == 0:
            m = re.match(r"^\s*([A-Za-z_][\w-]*)\s*=\s*(.*)$", line)
            cur = m.group(1) if m else None
            if m:
                attrs[cur] = m.group(2).strip()
        elif cur:
            attrs[cur] += " " + line.strip()
        depth += _delta(line)
    return attrs


def parse(source: str) -> list[Block]:
    lines = source.splitlines()
    blocks: list[Block] = []
    i = 0
    while i < len(lines):
        m = HEAD.match(_strip(lines[i]))
        if not m:
            i += 1
            continue
        depth, j = _delta(lines[i]), i
        while depth > 0 and j + 1 < len(lines):
            j += 1
            depth += _delta(_strip(lines[j]))
        inner = lines[i + 1:j]
        blk = Block(m.group(1), re.findall(r'"([^"]*)"', m.group(2)), i + 1, j + 1, "\n".join(inner), _attrs(inner))
        k = 0
        while k < len(inner):
            cm = re.match(r'^\s*([A-Za-z_][\w-]*)(?:\s+"[^"]*")*\s*\{', _strip(inner[k]))
            if cm:
                d, e = _delta(inner[k]), k
                while d > 0 and e + 1 < len(inner):
                    e += 1
                    d += _delta(_strip(inner[e]))
                blk.children.append(Block(cm.group(1), [], i + 2 + k, i + 2 + e, "\n".join(inner[k + 1:e]), _attrs(inner[k + 1:e])))
                k = e
            k += 1
        blocks.append(blk)
        i = j + 1
    return blocks
