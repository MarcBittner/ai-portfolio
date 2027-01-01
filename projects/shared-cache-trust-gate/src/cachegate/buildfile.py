"""Reads and edits the BUILD file. It is parsed as data and never run."""

import ast
import json
import posixpath
from dataclasses import dataclass, field

LISTS = ("inputs", "deps", "env", "outputs", "args")
MAX_TARGETS = 12


class BuildError(ValueError):
    pass


@dataclass
class Action:
    name: str
    run: str
    test: bool
    inputs: list[str] = field(default_factory=list)
    deps: list[str] = field(default_factory=list)
    env: list[str] = field(default_factory=list)
    outputs: list[str] = field(default_factory=list)
    args: list[str] = field(default_factory=list)


def calls(text: str) -> list[ast.Call]:
    try:
        body = ast.parse(text).body
    except SyntaxError as error:
        raise BuildError(f"BUILD line {error.lineno}: {error.msg}") from None
    except (ValueError, RecursionError, MemoryError):
        raise BuildError("BUILD cannot be read: it is nested too deeply or holds a zero byte") from None
    found = []
    for node in body:
        call = node.value if isinstance(node, ast.Expr) else None
        if not (isinstance(call, ast.Call) and isinstance(call.func, ast.Name) and call.func.id in ("action", "test")):
            raise BuildError(f"BUILD line {node.lineno}: only action(...) and test(...) are known here")
        if call.args:
            raise BuildError(f"BUILD line {node.lineno}: write each value as name = value")
        found.append(call)
    return found


def text_value(node: ast.expr, what: str) -> str:
    if isinstance(node, ast.Constant) and isinstance(node.value, str) and node.value and "\0" not in node.value:
        return node.value
    raise BuildError(f"BUILD line {node.lineno}: {what} must be plain text in quotes")


def plain_path(path: str, line: int) -> str:
    folder = path.endswith("/")
    clean = posixpath.normpath(path)
    if clean.startswith(("/", "..")) or clean == ".":
        raise BuildError(f"BUILD line {line}: {path} must be a path inside the workspace")
    return clean + "/" if folder else clean


def read_call(call: ast.Call) -> Action:
    values: dict = {}
    for key in call.keywords:
        line = key.value.lineno
        if key.arg in ("name", "run"):
            values[key.arg] = text_value(key.value, key.arg)
        elif key.arg in LISTS:
            if not isinstance(key.value, ast.List):
                raise BuildError(
                    f'BUILD line {line}: {key.arg} must be a list of names; to declare a whole folder, write "folder/"'
                )
            values[key.arg] = [text_value(e, f"each entry of {key.arg}") for e in key.value.elts]
            if key.arg in ("inputs", "outputs"):
                values[key.arg] = [plain_path(p, line) for p in values[key.arg]]
        else:
            raise BuildError(f"BUILD line {line}: {key.arg} is not known; use name, run, {', '.join(LISTS)}")
    line, test = call.lineno, call.func.id == "test"
    for need in ("name", "run"):
        if need not in values:
            raise BuildError(f"BUILD line {line}: {need} is missing")
    values["run"] = plain_path(values["run"], line)
    if not test and not values.get("outputs"):
        raise BuildError(f"BUILD line {line}: an action needs outputs; only a test may have none")
    if any(o.endswith("/") for o in values.get("outputs", [])):
        raise BuildError(f"BUILD line {line}: outputs are files, not folders")
    return Action(test=test, **values)


def parse(text: str) -> list[Action]:
    """The targets, each after the ones it needs."""
    actions = [read_call(c) for c in calls(text)]
    if not actions:
        raise BuildError("BUILD has no targets")
    if len(actions) > MAX_TARGETS:
        raise BuildError(f"BUILD has {len(actions)} targets; this demo runs at most {MAX_TARGETS}")
    by_name: dict[str, Action] = {}
    made: dict[str, str] = {}
    for a in actions:
        if a.name in by_name:
            raise BuildError(f"BUILD names {a.name} twice")
        by_name[a.name] = a
        for o in a.outputs:
            if o in made:
                raise BuildError(f"BUILD: both {made[o]} and {a.name} write {o}")
            made[o] = a.name
    order: list[Action] = []
    state: dict[str, int] = {}

    def visit(a: Action):
        if state.get(a.name) == 1:
            raise BuildError(f"BUILD: {a.name} needs itself, in a circle of deps")
        if a.name in state:
            return
        state[a.name] = 1
        for d in a.deps:
            if d not in by_name:
                raise BuildError(f"BUILD: {a.name} needs {d}, but there is no target named {d}")
            visit(by_name[d])
        state[a.name] = 2
        order.append(a)

    for a in actions:
        visit(a)
    return order


def declare(text: str, name: str, add: list[list[str]]) -> str:
    """Add entries to the lists of one target and leave every other character alone."""
    for list_name, entry in add:
        if list_name not in ("inputs", "deps", "env"):
            raise BuildError(f"{list_name} cannot be added to")
        found = {a.name: a for a in parse(text)}
        if name not in found:
            raise BuildError(f"BUILD has no target named {name}")
        if entry not in getattr(found[name], list_name):
            text = insert(text, name, list_name, entry)
    parse(text)
    return text


def insert(text: str, name: str, list_name: str, entry: str) -> str:
    call = next(c for c in calls(text) if any(k.arg == "name" and k.value.value == name for k in c.keywords))
    lines = text.encode().split(b"\n")
    quoted = json.dumps(entry, ensure_ascii=False).encode()
    node = next((k.value for k in call.keywords if k.arg == list_name), None)

    def put(line: int, column: int, new: bytes):
        lines[line - 1] = lines[line - 1][:column] + new + lines[line - 1][column:]

    if node is None:
        last = call.keywords[-1]
        indent = lines[last.lineno - 1][: last.col_offset]
        own_line = not indent.strip()
        new = b"%s = [%s]" % (list_name.encode(), quoted)
        put(last.value.end_lineno, last.value.end_col_offset, b",\n" + indent + new if own_line else b", " + new)
    elif not node.elts:
        put(node.lineno, node.col_offset + 1, quoted)
    else:
        last = node.elts[-1]
        indent = lines[last.lineno - 1][: last.col_offset]
        rest = lines[last.end_lineno - 1][last.end_col_offset :]
        if not indent.strip() and node.end_lineno > last.end_lineno:
            if not rest.lstrip().startswith(b","):
                put(last.end_lineno, last.end_col_offset, b",")
            lines.insert(last.end_lineno, indent + quoted + b",")
        else:
            put(last.end_lineno, last.end_col_offset, b", " + quoted)
    return b"\n".join(lines).decode()
