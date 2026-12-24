"""Reads a Markdown guide: what it says before the first step, the steps, their commands and the output they show."""
import re
from dataclasses import dataclass, field

PLACEHOLDER = re.compile(r"<([A-Za-z][\w-]*)>")
PRIVATE = r"\b(private|internal|inside|lan|local)\b"
UPLINK = r"\b(uplink|public|internet|outside|external|wan)\b"


@dataclass
class Block:
    kind: str  # bash or text
    where: str  # gateway or app
    first: int  # line numbers in the guide, counted from 0: first and last line inside the fence
    last: int
    commands: list = field(default_factory=list)  # (first line, last line, text)


@dataclass
class Step:
    number: int
    title: str
    line: int
    blocks: list = field(default_factory=list)


@dataclass
class Guide:
    lines: list
    title: str = ""
    names: dict = field(default_factory=dict)  # placeholder -> what the guide says about it
    before: tuple | None = None  # first and last line of the part before the first step
    steps: list = field(default_factory=list)


def parse(text):
    g = Guide(text.split("\n"))
    block, section = None, None
    for n, line in enumerate(g.lines):
        fence = re.match(r"^\s*(```+|~~~+)\s*([\w-]*)\s*([\w-]*)", line)
        if block:
            if fence and not fence[2]:
                block.last = n - 1
                block = None
            continue
        if fence:
            kind = "bash" if fence[2] in ("bash", "sh", "shell", "console") else "text"
            block = Block(kind, "app" if fence[3] == "app" else "gateway", n + 1, len(g.lines) - 1)
            if g.steps and section == "step" and fence[2] in ("bash", "sh", "shell", "console", "text", "output", ""):
                g.steps[-1].blocks.append(block)
            continue
        head = re.match(r"^(#{1,4})\s+(.*?)\s*$", line)
        if not head:
            if section == "before":
                g.before = (g.before[0], n if line.strip() else g.before[1])
                for name in PLACEHOLDER.findall(line):
                    g.names.setdefault(name, line)
            continue
        step = re.match(r"^(?:step\s+)?(\d+)\s*[.:)]?\s+(.*)$", head[2], re.IGNORECASE)
        if step:
            last = g.steps[-1].number if g.steps else -1
            number = int(step[1]) if len(step[1]) < 5 else 0
            g.steps.append(Step(number if number > last else last + 1, step[2], n))
            section = "step"
        elif not g.steps and re.search(r"\b(before|prerequisit|requirement|you need|assum)", head[2], re.IGNORECASE):
            section, g.before = "before", (n, n)
        else:
            if head[1] == "#" and not g.title:
                g.title = head[2]
            section = None
    for s in g.steps:
        for b in s.blocks:
            if b.kind == "bash":
                b.commands = _commands(g.lines, b)
    return g


def _commands(lines, block):
    out, n = [], block.first
    while n <= block.last:
        first, text = n, re.sub(r"^\s*(\$|#(?=\s*(?:ip|nft|sysctl|ping|systemctl)\s))\s+", "", lines[n])
        n += 1
        if not text.strip() or text.strip().startswith("#"):
            continue
        end = re.search(r"<<-?\s*['\"]?(\w+)['\"]?", text)
        if end:
            while n <= block.last:
                text += "\n" + lines[n]
                n += 1
                if lines[n - 1].strip() == end[1]:
                    break
        else:
            while text.endswith("\\") and n <= block.last:
                text = text[:-1].rstrip() + " " + lines[n].strip()
                n += 1
        out.append((first, n - 1, text))
    return out


def meaning(sentence, uplink, private):
    """What a reader on this machine fills in for a name the guide explains with this sentence."""
    given = re.search(r"`?<[\w-]+>`?\s*=\s*`?([^\s`]+)`?", sentence)
    if given:
        return given[1].rstrip(".,;")
    rest = PLACEHOLDER.sub(" ", sentence)
    first = [(m.start(), device) for rx, device in ((PRIVATE, private), (UPLINK, uplink)) if (m := re.search(rx, rest, re.IGNORECASE))]
    return min(first)[1] if first else None
