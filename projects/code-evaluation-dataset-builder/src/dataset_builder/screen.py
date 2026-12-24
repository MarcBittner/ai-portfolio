"""Static screen applied to every piece of code before it runs: attempts, references, custom tasks."""

import ast

ALLOWED_IMPORTS = frozenset(
    {"math", "itertools", "collections", "re", "heapq", "bisect", "functools", "string",
     "json", "typing", "dataclasses", "statistics", "operator", "decimal", "fractions",
     "__future__"}
)
FORBIDDEN_NAMES = frozenset(
    {"exec", "eval", "open", "compile", "__import__", "globals", "locals", "vars", "getattr",
     "setattr", "delattr", "input", "breakpoint", "memoryview", "help", "exit", "quit"}
)
MAX_CHARS = 6000


def screen(code: str) -> tuple[ast.Module | None, str | None]:
    """Returns (tree, None) when the code may run, else (tree-or-None, reason)."""
    if len(code) > MAX_CHARS:
        return None, f"code longer than {MAX_CHARS} characters"
    try:
        code.encode()
        tree = ast.parse(code)
    except SyntaxError as exc:
        return None, f"syntax:{exc.msg} (line {exc.lineno})"
    except (RecursionError, MemoryError, ValueError):
        return None, "syntax:nested too deeply or not valid text"
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name.split(".")[0] not in ALLOWED_IMPORTS:
                    return tree, f"import of '{alias.name}' is not allowed"
        elif isinstance(node, ast.ImportFrom):
            if node.level or (node.module or "").split(".")[0] not in ALLOWED_IMPORTS:
                return tree, f"import from '{node.module}' is not allowed"
        elif isinstance(node, ast.Name) and node.id in FORBIDDEN_NAMES:
            return tree, f"use of '{node.id}' is not allowed"
        elif isinstance(node, ast.Attribute) and node.attr.startswith("__"):
            return tree, f"access to '{node.attr}' is not allowed"
    return tree, None
