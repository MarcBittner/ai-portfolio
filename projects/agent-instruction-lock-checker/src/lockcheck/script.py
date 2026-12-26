"""Reads the part of an Agent Script file that decides what an agent is able to do."""
import re
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

MAX_LINES = 1500
KNOWN_BLOCKS = ("config", "system", "language", "connection", "knowledge", "variables")
CODE = re.compile(r"\brun\s+@actions|\btransition\s+to\b|\bset\s+@variables|@utils\.")
PROMISE = re.compile(r"\b(always|never|must|only|do not|don't|before you|make sure|under no)\b", re.IGNORECASE)


class ScriptError(ValueError):
    pass


@dataclass
class Variable:
    name: str
    kind: str
    start: object
    line: int
    linked: bool = False  # filled from outside, so its first value is not known


@dataclass
class Condition:
    holds: Callable[[dict], bool]
    names: set[str]
    numbers: dict[str, set[float]]
    texts: dict[str, set[str]]
    pairs: set[tuple[str, str]] = field(default_factory=set)  # variables compared with each other


@dataclass
class Move:
    """One thing the model may choose to do in a topic."""
    name: str
    kind: str  # action, transition, escalate, set
    target: str
    line: int
    indent: int
    last_line: int = 0
    inputs: dict[str, str] = field(default_factory=dict)
    sets: dict[str, str] = field(default_factory=dict)
    locks: list[Condition] = field(default_factory=list)
    lock_texts: list[str] = field(default_factory=list)

    @property
    def lock_text(self) -> str:
        return " and ".join(self.lock_texts)

    def open(self, facts: dict) -> bool:
        return all(c.holds(facts) for c in self.locks)


@dataclass
class Topic:
    name: str
    line: int
    description: str = ""
    actions: dict[str, str] = field(default_factory=dict)  # name to description
    action_lines: dict[str, int] = field(default_factory=dict)
    moves: list[Move] = field(default_factory=list)
    promises: list[tuple[int, str]] = field(default_factory=list)


@dataclass
class Script:
    start: str
    topics: dict[str, Topic]
    variables: dict[str, Variable]
    unread: list[tuple[int, str]]
    lines: list[str]


def split_note(line: str) -> tuple[str, str]:
    """The line without a note after it, and the note. A # inside quotes is not a note."""
    m = re.match(r"""((?:"[^"]*"|'[^']*'|[^"'#])*)(\s#.*)$""", line)
    return (m[1].rstrip(), line[len(m[1].rstrip()):]) if m and not line.lstrip().startswith("|") else (line, "")


def sample() -> str:
    return (Path(__file__).parent / "sample.agent").read_text()


TOKEN = re.compile(r"""\s*(@variables\.\w+|"[^"]*"|'[^']*'|-?\d+(?:\.\d+)?|==|!=|<=|>=|<|>|\(|\)|[A-Za-z]+)""")
COMPARE = {
    "==": lambda a, b: a == b, "is": lambda a, b: a == b, "!=": lambda a, b: a != b,
    "<=": lambda a, b: _ordered(a, b) and a <= b, ">=": lambda a, b: _ordered(a, b) and a >= b,
    "<": lambda a, b: _ordered(a, b) and a < b, ">": lambda a, b: _ordered(a, b) and a > b,
}


def _ordered(a, b) -> bool:
    return all(isinstance(x, int | float) and not isinstance(x, bool) for x in (a, b))


def read_condition(text: str, known: set[str]) -> Condition:
    tokens, at = [], 0
    text = text.strip()
    while at < len(text):
        m = TOKEN.match(text, at)
        if not m:
            raise ScriptError(f"the condition '{text[:80]}' cannot be read at '{text[at:at + 12]}'")
        tokens.append(m[1])
        at = m.end()
    if len(tokens) > 120:
        raise ScriptError("a condition is too long")
    names, numbers, texts, pairs = set(), {}, {}, set()
    pos = 0

    def peek():
        return tokens[pos] if pos < len(tokens) else ""

    def take():
        nonlocal pos
        if pos >= len(tokens):
            raise ScriptError(f"the condition '{text[:80]}' ends too early")
        pos += 1
        return tokens[pos - 1]

    def value():
        t = take()
        if t.startswith("@variables."):
            name = t.removeprefix("@variables.")
            if name not in known:
                raise ScriptError(f"there is no variable '{name}'")
            names.add(name)
            return name, None
        if t[0] in "\"'":
            return None, t[1:-1]
        if t.lower() in ("true", "false", "none"):
            return None, {"true": True, "false": False, "none": None}[t.lower()]
        try:
            return None, float(t)
        except ValueError:
            raise ScriptError(f"'{t}' is not a variable, a number, a text or True or False") from None

    def compare():
        if peek() == "(":
            take()
            inner = either()
            if take() != ")":
                raise ScriptError(f"a bracket is not closed in '{text[:80]}'")
            return inner
        name, fixed = value()
        if peek() in COMPARE:
            op = take()
            negate = op == "is" and peek() == "not"
            if negate:
                take()
            other, limit = value()
            for a, b in ((name, limit), (other, fixed)):
                if a and isinstance(b, float):
                    numbers.setdefault(a, set()).add(b)
                elif a and isinstance(b, str):
                    texts.setdefault(a, set()).add(b)
            if name and other:
                pairs.add((name, other))
            test = COMPARE[op]
            return lambda f: test(f[name] if name else fixed, f[other] if other else limit) is not negate
        if not name:
            raise ScriptError(f"'{text[:80]}' compares nothing")
        numbers.setdefault(name, set()).add(0.0)
        texts.setdefault(name, set()).add("")
        return lambda f: bool(f[name])

    def no():
        if peek() == "not":
            take()
            inner = no()
            return lambda f: not inner(f)
        return compare()

    def both():
        left = no()
        while peek() == "and":
            take()
            a, b = left, no()
            def left(f, a=a, b=b):
                return a(f) and b(f)
        return left

    def either():
        left = both()
        while peek() == "or":
            take()
            a, b = left, both()
            def left(f, a=a, b=b):
                return a(f) or b(f)
        return left

    holds = either()
    if pos != len(tokens):
        raise ScriptError(f"'{peek()}' is not expected in '{text[:80]}'")
    return Condition(holds, names, numbers, texts, pairs)


def _text(raw: str) -> str:
    return raw.strip().strip("\"'")


def _variable(name: str, rest: str, n: int) -> Variable:
    m = re.fullmatch(r"(?:(?:mutable|linked)\s+)?(\w+)(?:\s*=\s*(.+))?", rest.strip())
    if not m:
        raise ScriptError(f"Line {n}: the variable '{name}' cannot be read")
    kind = {"boolean": "boolean", "number": "number", "integer": "number", "currency": "number"}.get(m[1].lower(), "string")
    raw = (m[2] or "").strip()
    if raw in ("", "None"):
        start: object = None
    elif kind == "boolean":
        start = raw.lower() == "true"
    elif kind == "number":
        try:
            start = float(raw)
        except ValueError:
            raise ScriptError(f"Line {n}: '{raw[:30]}' is not a number") from None
    else:
        start = _text(raw)
    return Variable(name, kind, start, n, rest.strip().startswith("linked"))


def parse(text: str) -> Script:
    lines = text.replace("\r\n", "\n").split("\n")
    if len(lines) > MAX_LINES:
        raise ScriptError(f"The script has more than {MAX_LINES} lines")
    variables: dict[str, Variable] = {}
    topics: dict[str, Topic] = {}
    unread: list[tuple[int, str]] = []
    start, topic, block, block_at = "", None, "", 0
    path: list[tuple[int, str]] = []
    move: Move | None = None
    action = ""

    for n, raw in enumerate(lines, 1):
        line = split_note(raw)[0].strip()
        if not line or line.startswith("#"):
            continue
        if "\t" in raw[: len(raw) - len(raw.lstrip())]:
            raise ScriptError(f"Line {n}: use spaces, not tabs, to indent")
        indent = len(raw) - len(raw.lstrip(" "))
        while path and path[-1][0] >= indent:
            path.pop()
        if move and indent <= move.indent:
            move = None
        if indent == 0:
            topic, move, action = None, None, ""
            if m := re.fullmatch(r"(start_agent|topic|subagent)\s+(\w+)\s*:", line):
                if m[2] in topics:
                    raise ScriptError(f"Line {n}: two topics are called '{m[2]}'")
                topic = topics[m[2]] = Topic(m[2], n)
                if m[1] == "start_agent":
                    if start:
                        raise ScriptError(f"Line {n}: there are two start_agent blocks")
                    start = m[2]
                block = "topic"
            else:
                block = line.split(":")[0].split()[0]
                if block not in KNOWN_BLOCKS:
                    unread.append((n, line))
            block_at = n
            path = [(0, block)]
            continue
        keys = [k for _, k in path]
        if block == "variables" and len(path) == 1:
            if m := re.fullmatch(r"(\w+)\s*:\s*(.+)", line):
                variables[m[1]] = _variable(m[1], m[2], n)
            else:
                unread.append((n, line))
            path.append((indent, "variable"))
            continue
        if block != "topic" or topic is None:
            if block not in KNOWN_BLOCKS and block_at != n:
                unread.append((n, line))
            continue

        if keys[1:2] == ["actions"]:
            m = re.match(r"(\w+)\s*:\s*(.*)", line)
            if len(path) == 2 and m:
                action = m[1]
                topic.actions[action], topic.action_lines[action] = "", n
            elif m and m[1] == "description" and len(path) == 3:
                topic.actions[action] = _text(m[2])
            path.append((indent, m[1] if m else line))
            continue
        if keys[1:3] == ["reasoning", "actions"]:
            if move is None:
                m = re.fullmatch(r"(\w+)\s*:\s*@(\w+)\.(\w+)(?:\s+to\s+@(?:topic|subagent)\.(\w+))?", line)
                kinds = {"transition": "transition", "escalate": "escalate", "setVariables": "set"}
                if m and m[2] == "actions" and not m[4]:
                    move = Move(m[1], "action", m[3], n, indent, n)
                elif m and m[2] == "utils" and m[3] in kinds and bool(m[4]) == (m[3] == "transition"):
                    move = Move(m[1], kinds[m[3]], m[4] or m[3], n, indent, n)
                elif m and m[2] in ("topic", "subagent"):
                    move = Move(m[1], "transition", m[3], n, indent, n)
                else:
                    unread.append((n, line))
                    continue
                topic.moves.append(move)
                continue
            move.last_line = n
            if m := re.fullmatch(r"available when\s+(.+)", line):
                move.lock_texts.append(m[1])
                try:
                    move.locks.append(read_condition(m[1], set(variables)))
                except ScriptError as e:
                    raise ScriptError(f"Line {n}: {e}") from None
            elif m := re.fullmatch(r"with\s+(\w+)\s*=\s*(.+)", line):
                move.inputs[m[1]] = m[2]
            elif m := re.fullmatch(r"set\s+@variables\.(\w+)\s*=\s*(.+)", line):
                if m[1] not in variables:
                    raise ScriptError(f"Line {n}: there is no variable '{m[1]}'")
                move.sets[m[1]] = m[2]
            elif not re.match(r"(description|label|progress_indicator_message)\s*:", line):
                unread.append((n, line))
            continue
        if "instructions" in keys:
            if line.startswith("|") or not CODE.search(line) and not re.match(r"(if|else|elif)\b", line):
                if PROMISE.search(line):
                    topic.promises.append((n, line.lstrip("| ").strip()))
            elif CODE.search(line):
                unread.append((n, line))
            path.append((indent, "text"))
            continue
        m = re.match(r"(\w+)\s*:\s*(.*)", line)
        key = m[1] if m else line
        if len(path) == 1 and key == "description" and m:
            topic.description = _text(m[2])
        elif key == "instructions" and m and m[2].strip("-> |"):
            said = _text(m[2].lstrip("-> |"))
            if PROMISE.search(said):
                topic.promises.append((n, said))
        elif not m or {"before_reasoning", "after_reasoning"} & {key, *keys}:
            unread.append((n, line))
        path.append((indent, key))

    if not start:
        raise ScriptError("The script has no start_agent block, so there is no place to begin")
    for t in topics.values():
        for mv in t.moves:
            if mv.kind == "transition" and mv.target not in topics:
                raise ScriptError(f"Line {mv.line}: there is no topic '{mv.target}'")
            if mv.kind == "action" and mv.target not in t.actions:
                raise ScriptError(f"Line {mv.line}: action '{mv.target}' is not declared in topic '{t.name}'")
            for name in mv.inputs if mv.kind == "set" else ():
                if name not in variables:
                    raise ScriptError(f"Line {mv.line}: there is no variable '{name}'")
    return Script(start, topics, variables, unread, lines)
