"""Split a Terraform file or a Kubernetes manifest into editable resource blocks."""

import re
from dataclasses import dataclass

import yaml

HEAD = re.compile(r'^resource\s+"([\w-]+)"\s+"([\w-]+)"\s*\{', re.M)


@dataclass
class Block:
    path: str
    kind: str
    name: str
    text: str

    @property
    def address(self) -> str:
        return f"{self.kind}.{self.name}"


class ParseError(ValueError):
    pass


def _end(src: str, start: int) -> int:
    depth, quoted, i = 0, False, start
    while i < len(src):
        c = src[i]
        if quoted:
            if c == "\\":
                i += 1
            elif c == '"':
                quoted = False
        elif src.startswith("<<", i):
            m = re.match(r"<<-?(\w+)\n", src[i:])
            if m:
                close = re.compile(rf"^\s*{m[1]}\s*$", re.M).search(src, i + m.end())
                if not close:
                    raise ParseError("unterminated heredoc")
                i = close.end()
                continue
        elif c == '"':
            quoted = True
        elif c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0:
                return i + 1
        i += 1
    raise ParseError("unbalanced braces")


def terraform(path: str, src: str) -> list[Block]:
    # Comments are dropped first so a commented-out setting cannot satisfy a rule.
    src = re.sub(r"^\s*(#|//).*$", "", src, flags=re.M)
    return [
        Block(path, m[1], m[2], src[m.start() : _end(src, m.end() - 1)])
        for m in HEAD.finditer(src)
    ]


def kubernetes(path: str, src: str) -> list[Block]:
    out = []
    for doc in re.split(r"^---\s*$", src, flags=re.M):
        if not doc.strip():
            continue
        try:
            obj = yaml.safe_load(doc)
        except yaml.YAMLError as e:
            raise ParseError(f"{path}: not valid YAML") from e
        if isinstance(obj, dict) and obj.get("kind"):
            meta = obj.get("metadata")
            name = meta.get("name", "unnamed") if isinstance(meta, dict) else "unnamed"
            out.append(Block(path, str(obj["kind"]), str(name), doc.strip("\n")))
    return out


def parse(files: dict[str, str]) -> list[Block]:
    out: list[Block] = []
    for path, src in files.items():
        if path.endswith(".tf"):
            found = terraform(path, src)
        elif path.endswith((".yaml", ".yml")):
            found = kubernetes(path, src)
        else:
            raise ParseError(f"{path}: only .tf, .yaml and .yml are read")
        # A gate that cannot read a file must not pass it.
        if src.strip() and not found:
            raise ParseError(f"{path}: no resources could be read")
        out += found
    return out
