"""Loads an untrusted solution with a narrow set of builtins and imports.

This limits what a visitor's code can reach inside a disposable, unprivileged container.
It is not a boundary to rely on for hostile code on a machine that holds anything of value.
"""

import ast
import builtins
import types
from pathlib import Path

LIBRARIES = ("bisect", "collections", "functools", "heapq", "itertools", "math")
_BUILTIN_NAMES = (
    "abs all any bool bytes callable chr dict divmod enumerate filter float frozenset hash "
    "int isinstance issubclass iter len list map max min next object ord pow print property "
    "range repr reversed round set slice sorted staticmethod classmethod str sum super tuple zip "
    "ArithmeticError AssertionError AttributeError Exception IndexError KeyError LookupError "
    "NotImplementedError RuntimeError StopIteration TypeError ValueError ZeroDivisionError "
    "__build_class__"
)
SAFE_NAMES = _BUILTIN_NAMES.split()
FRAME_PREFIXES = ("gi_", "cr_", "ag_", "f_", "tb_", "co_")
MAX_SOURCE = 6000


class Rejected(Exception):
    pass


def check(source: str, local_modules: tuple[str, ...] = ()) -> None:
    if len(source) > MAX_SOURCE:
        raise Rejected(f"the solution is longer than {MAX_SOURCE} characters")
    try:
        tree = ast.parse(source)
    except SyntaxError as err:
        raise Rejected(f"syntax error on line {err.lineno}: {err.msg}") from None
    for node in ast.walk(tree):
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            names = [a.name for a in node.names] if isinstance(node, ast.Import) else [node.module]
            for name in names:
                if name not in LIBRARIES + local_modules:
                    raise Rejected(f"import of {name!r} is not allowed")
        name = None
        if isinstance(node, ast.Attribute):
            name = node.attr
            if name.startswith(FRAME_PREFIXES) or name in ("format", "format_map"):
                raise Rejected(f"attribute {name!r} is not allowed")
        elif isinstance(node, ast.Name):
            name = node.id
        elif isinstance(node, ast.alias):
            name = node.name
        if name and name.startswith("__") and name not in ("__init__", "__name__"):
            raise Rejected(f"name {name!r} is not allowed")


def _public(module: types.ModuleType) -> types.SimpleNamespace:
    names = getattr(module, "__all__", None) or [n for n in dir(module) if not n.startswith("_")]
    return types.SimpleNamespace(
        **{
            n: getattr(module, n)
            for n in names
            if not isinstance(getattr(module, n), types.ModuleType)
        }
    )


def load(repo: Path, target: str, source: str) -> dict:
    """Execute the repository with `source` in place of module `target`; return its namespace."""
    files = {p.stem: p.read_text() for p in repo.glob("*.py")}
    files[target] = source
    loaded: dict[str, types.SimpleNamespace] = {}
    safe = {n: getattr(builtins, n) for n in SAFE_NAMES}

    def importer(name, globs=None, locs=None, fromlist=(), level=0):
        if level or name not in LIBRARIES and name not in files:
            raise ImportError(f"import of {name!r} is not allowed")
        if name in LIBRARIES:
            return _public(__import__(name))
        if name not in loaded:
            loaded[name] = types.SimpleNamespace(**run(name))
        return loaded[name]

    def run(name: str) -> dict:
        check(files[name], tuple(files))
        space = {"__builtins__": {**safe, "__import__": importer}, "__name__": name}
        exec(compile(files[name], f"{name}.py", "exec"), space)  # noqa: S102
        return space

    return run(target)
