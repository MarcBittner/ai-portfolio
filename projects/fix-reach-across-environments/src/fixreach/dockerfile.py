"""The parts of a Dockerfile that decide what ships: the FROM chain of the final stage and its apt lines."""

import re
from dataclasses import dataclass, field


@dataclass
class Build:
    base: str
    base_line: int
    installs: list[str] = field(default_factory=list)


def _instructions(text: str):
    buffer, start = "", 0
    for number, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if line.startswith("#"):
            continue
        if not buffer:
            start = number
        if line.endswith("\\"):
            buffer += line[:-1].strip() + " "
            continue
        buffer += line
        if buffer:
            word, _, rest = buffer.partition(" ")
            yield start, word.upper(), rest.strip()
        buffer = ""


def parse_apt(command: str) -> tuple[bool, list[tuple[str, str | None]]]:
    """Returns whether the line upgrades everything, and the packages it installs with any pinned version."""
    upgrade, packages = False, []
    for part in re.split(r"&&|\|\||;|\|", command):
        tokens = part.split()
        tool = next((i for i, t in enumerate(tokens) if t in ("apt-get", "apt")), None)
        if tool is None:
            continue
        words, skip = [], False
        for token in tokens[tool + 1 :]:
            if skip:
                skip = False
            elif token in ("-t", "-o", "--target-release", "--option"):
                skip = True
            elif not token.startswith("-"):
                words.append(token)
        if words and words[0] in ("upgrade", "dist-upgrade", "full-upgrade"):
            upgrade = True
        elif words and words[0] == "install":
            for word in words[1:]:
                name, _, version = word.strip("\"'").partition("=")
                packages.append((name, version or None))
    return upgrade, packages


def final_build(text: str) -> Build:
    args: dict[str, str] = {}
    stages: list[tuple[str, str, int, list[str]]] = []

    def expand(value: str) -> str:
        result = re.sub(r"\$\{(\w+)\}|\$(\w+)", lambda m: args.get(m[1] or m[2], m[0]), value)
        if len(result) > 1000:
            raise ValueError("an ARG value expands to something too long")
        return result

    for line, word, rest in _instructions(text):
        if word == "ARG" and not stages:
            name, _, value = rest.partition("=")
            args[name.strip()] = expand(value.strip().strip("\"'"))
        elif word == "FROM":
            tokens = [t for t in rest.split() if not t.startswith("--")]
            if not tokens:
                raise ValueError(f"line {line}: FROM has no image")
            alias = tokens[2] if len(tokens) > 2 and tokens[1].upper() == "AS" else ""
            stages.append((expand(tokens[0]), alias, line, []))
        elif word == "RUN" and stages:
            upgrade, packages = parse_apt(rest)
            if upgrade or packages:
                stages[-1][3].append(rest)
    if not stages:
        raise ValueError("no FROM instruction")

    index = len(stages) - 1
    base, _, line, runs = stages[index]
    installs = list(runs)
    while True:
        parent = next((i for i in range(index - 1, -1, -1) if stages[i][1] and stages[i][1] == base), None)
        if parent is None:
            return Build(base, line, installs)
        index = parent
        base, _, line, runs = stages[index]
        installs = runs + installs
