"""Reads BIG-IP configuration text (bigip.conf or `tmsh list` output) and edits single objects in place."""

import re
from bisect import bisect_right
from dataclasses import dataclass, field, replace
from functools import cached_property

MODULES = {
    "ltm", "gtm", "apm", "asm", "sys", "net", "auth", "cm", "security", "cli", "pem", "ilx", "wom",
    "analytics", "vcmp", "saas", "api-protection",
}
# These bodies are Tcl: a quote there does not hide a brace.
RAW_KINDS = {"ltm rule", "gtm rule", "cli script", "sys icall script", "sys application template"}
MAX_DEPTH = 60

_HEADER = re.compile(r"([^\n{}]*)\{")
_BRACE = re.compile(r'\\.|"(?:\\.|[^"\\])*"|[{}]', re.DOTALL)
_RAW_BRACE = re.compile(r"\\.|[{}]", re.DOTALL)
# An escaped quote is a token of its own, so a quote that is never closed is searched for only once.
_TOKEN = re.compile(r'"(?:\\.|[^"\\])*"|[{}\n]|(?:\\[^\n]|[^{}\n"\\])+|["\\]', re.DOTALL)


class ConfError(ValueError):
    pass


def full_name(name: str) -> str:
    return name if not name or name.startswith("/") else f"/Common/{name}"


def short_name(name: str) -> str:
    return name.removeprefix("/Common/")


@dataclass
class Entry:
    head: str
    line: int
    start: int
    end: int
    body: list["Entry"] | None = None

    def walk(self):
        yield self
        for child in self.body or []:
            yield from child.walk()


def _find(entries: list[Entry], key: str) -> Entry | None:
    return next((e for e in entries if e.head == key or e.head.startswith(key + " ")), None)


def entry_value(entries: list[Entry], key: str) -> str | None:
    e = _find(entries, key)
    if e is None or e.body is not None or e.head == key:
        return None
    return e.head[len(key) + 1 :].strip().strip('"')


@dataclass(frozen=True)
class Obj:
    kind: str
    name: str
    text: str
    line: int
    start: int = -1
    end: int = -1
    added: bool = field(default=False, compare=False)

    @cached_property
    def body(self) -> list[Entry]:
        if self.kind in RAW_KINDS:
            return []
        return _parse_body(self.text, self.line)

    def find(self, key: str) -> Entry | None:
        return _find(self.body, key)

    def value(self, key: str) -> str | None:
        return entry_value(self.body, key)

    def block(self, key: str) -> list[Entry] | None:
        e = self.find(key)
        return e.body if e else None

    def flag(self, key: str) -> bool:
        return any(e.head == key for e in self.body)

    def cut(self, start: int, end: int, new: str) -> "Obj":
        return replace(self, text=self.text[:start] + new + self.text[end:])

    def add_line(self, key: str, line: str) -> "Obj":
        """Adds one line to the block `key`, or a new block when the object has none."""
        e = self.find(key)
        if e is None or e.body is None:
            at = self.text.rindex("}")
            return self.cut(at, at, f"    {key} {{\n        {line}\n    }}\n")
        before = self.text[: e.end - 1].rstrip()
        return replace(self, text=f"{before}\n        {line}\n    }}{self.text[e.end :]}")


def _parse_body(text: str, first_line: int) -> list[Entry]:
    at = text.index("{") + 1
    line = first_line + text.count("\n", 0, at)
    root: list[Entry] = []
    stack = [root]
    opened: list[Entry] = []
    parts: list[str] = []
    head_at = at

    def take_head() -> tuple[str, int]:
        head = "".join(parts)
        parts.clear()
        return head.strip(), head_at + len(head) - len(head.lstrip())

    def close_line(end: int):
        head, start = take_head()
        if head:
            stack[-1].append(Entry(head, line, start, end))

    for m in _TOKEN.finditer(text, at):
        tok = m.group()
        if tok == "{":
            head, start = take_head()
            e = Entry(head, line, start if head else m.start(), -1, [])
            stack[-1].append(e)
            opened.append(e)
            stack.append(e.body)
            if len(stack) > MAX_DEPTH:
                raise ConfError(f"line {line}: blocks are nested too deep")
        elif tok == "}":
            close_line(m.start())
            if not opened:
                return root
            opened.pop().end = m.end()
            stack.pop()
        elif tok == "\n":
            close_line(m.start())
            line += 1
        else:
            if not parts:
                head_at = m.start()
            parts.append(tok)
            line += tok.count("\n")
    return root


class Conf:
    def __init__(self, source: str, objects: dict[tuple[str, str], Obj], shared: dict | None = None):
        self.source = source
        self.objects = objects
        self._shared = {} if shared is None else shared  # facts about the source text, kept across edits

    @cached_property
    def by_name(self) -> dict[str, list[Obj]]:
        out: dict[str, list[Obj]] = {}
        for o in self.objects.values():
            if o.name:
                out.setdefault(o.name, []).append(o)
        return out

    @property
    def bare_names(self) -> bool:
        """`tmsh list` leaves /Common/ out, so bare words may be references there."""
        if "bare" not in self._shared:
            self._shared["bare"] = any(
                o.text.split("{", 1)[0].split()[-1] == short_name(o.name) for o in self.objects.values() if o.name
            )
        return self._shared["bare"]

    @property
    def addresses(self) -> set[str]:
        if "addresses" not in self._shared:
            self._shared["addresses"] = set(re.findall(r"\d+\.\d+\.\d+\.\d+", self.source))
        return self._shared["addresses"]

    def words(self) -> set[str]:
        return {full_name(w.strip('"')) for o in self.objects.values() for top in o.body for e in top.walk()
                for w in e.head.split()}

    def only(self, virtuals: list[str], also: set[str] = frozenset()) -> "Conf":
        """The part these virtual servers lean on, and the objects named in `also`. The rest cannot change a check."""
        starts = [o for v in virtuals if (o := self.get("ltm virtual", v))]
        starts += [o for name in also for o in self.by_name.get(name, []) if o.kind != "ltm virtual"]
        keep = {(o.kind, o.name): o for o in starts}
        for o in starts:
            for found in self.reachable(o):
                keep[found.kind, found.name] = found
        return Conf(self.source, keep, self._shared)

    def get(self, kind: str, name: str | None) -> Obj | None:
        return self.objects.get((kind, full_name(name))) if name else None

    def put(self, obj: Obj) -> "Conf":
        return Conf(self.source, self.objects | {(obj.kind, obj.name): obj}, self._shared)

    def add(self, obj: Obj) -> "Conf":
        """Copies an object in, over the one of the same name if there is one."""
        old = self.objects.get((obj.kind, obj.name))
        if old and not old.added:
            return self.put(replace(old, text=obj.text))
        return self.put(replace(obj, start=-1, end=-1, added=True))

    def reachable(self, start: Obj) -> list[Obj]:
        """Every object the virtual server leans on, found by following names."""
        seen = {(start.kind, start.name)}
        queue, out = [start], []
        while queue:
            for e in (x for top in queue.pop().body for x in top.walk()):
                for word in e.head.split():
                    word = word.strip('"')
                    if not word.startswith("/") and not self.bare_names:
                        continue
                    for o in self.by_name.get(full_name(word), []):
                        if (o.kind, o.name) not in seen and o.kind != "ltm virtual":
                            seen.add((o.kind, o.name))
                            queue.append(o)
                            out.append(o)
        return out

    def render(self) -> str:
        kept = sorted((o for o in self.objects.values() if not o.added), key=lambda o: o.start)
        out, at = [], 0
        for o in kept:
            out += [self.source[at : o.start], o.text]
            at = o.end
        out.append(self.source[at:])
        for o in self.objects.values():
            if o.added:
                out.append(("" if "".join(out[-1:]).endswith("\n") else "\n") + o.text + "\n")
        return "".join(out)


def parse(text: str) -> Conf:
    text = text.replace("\r\n", "\n")
    breaks = [m.start() for m in re.finditer("\n", text)]

    def line_at(pos: int) -> int:
        return bisect_right(breaks, pos - 1) + 1

    objects: dict[tuple[str, str], Obj] = {}
    pos, size = 0, len(text)
    while pos < size:
        if text[pos].isspace() or text[pos] == "\ufeff":
            pos += 1
            continue
        if text[pos] == "#":
            end = text.find("\n", pos)
            pos = size if end < 0 else end
            continue
        m = _HEADER.match(text, pos)
        words = m.group(1).split() if m else []
        if len(words) < 2 or words[0] not in MODULES:
            raise ConfError(f"line {line_at(pos)}: expected an object such as 'ltm virtual /Common/vs_name {{'")
        kind, name = (" ".join(words), "") if len(words) == 2 else (" ".join(words[:-1]), full_name(words[-1]))
        depth, end = 1, -1
        for b in (_RAW_BRACE if kind in RAW_KINDS else _BRACE).finditer(text, m.end()):
            if b.group() == "{":
                depth += 1
            elif b.group() == "}":
                depth -= 1
                if depth == 0:
                    end = b.end()
                    break
        if end < 0:
            raise ConfError(f"line {line_at(pos)}: '{' '.join(words)[:80]}' has no closing brace")
        objects.pop((kind, name), None)
        objects[(kind, name)] = Obj(kind, name, text[pos:end], line_at(pos), pos, end)
        pos = end
    if not objects:
        raise ConfError("no configuration objects found")
    return Conf(text, objects)
