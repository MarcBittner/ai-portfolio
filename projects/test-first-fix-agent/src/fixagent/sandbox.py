"""Runs model-written Python: AST allowlist first, then a resource-limited subprocess with trimmed builtins."""
from __future__ import annotations

import ast
import json
import subprocess
import sys

ALLOWED_BUILTINS = [
    "abs", "all", "any", "bool", "dict", "divmod", "enumerate", "filter", "float", "int", "isinstance", "len",
    "list", "map", "max", "min", "pow", "range", "repr", "reversed", "round", "set", "sorted", "str", "sum",
    "tuple", "zip", "AssertionError", "ValueError", "KeyError", "TypeError", "Exception",
]
# str.format can walk into dunder attributes from inside a string, where the AST check cannot see it
BANNED_ATTRS = {"format", "format_map", "mro"}
BANNED_NODES = (ast.Import, ast.ImportFrom, ast.Global, ast.Nonlocal, ast.ClassDef, ast.While, ast.Pow,
                ast.AsyncFunctionDef, ast.Await, ast.With)

_RUNNER = r"""
import json, sys, builtins
try:
    import resource
    resource.setrlimit(resource.RLIMIT_CPU, (2, 2))
    resource.setrlimit(resource.RLIMIT_AS, (256 << 20, 256 << 20))
    resource.setrlimit(resource.RLIMIT_FSIZE, (0, 0))
except (ImportError, ValueError, OSError):
    pass
p = json.load(sys.stdin)
env = {"__builtins__": {n: getattr(builtins, n) for n in p["builtins"] if hasattr(builtins, n)}}
out = []
try:
    exec(p["source"], env)
    exec(p["tests"], env)
except Exception as e:
    out.append({"name": "load", "ok": False, "kind": "error", "detail": type(e).__name__ + ": " + str(e)[:160]})
else:
    for name in [n for n in env if n.startswith("test_")]:
        try:
            env[name]()
            out.append({"name": name, "ok": True, "kind": "pass", "detail": ""})
        except AssertionError as e:
            out.append({"name": name, "ok": False, "kind": "assert", "detail": str(e)[:160]})
        except Exception as e:
            out.append({"name": name, "ok": False, "kind": "error", "detail": type(e).__name__ + ": " + str(e)[:160]})
json.dump(out, sys.stdout)
"""


def unsafe_reason(code: str) -> str | None:
    if len(code) > 4000:
        return "code is longer than 4000 characters"
    try:
        tree = ast.parse(code)
    except (SyntaxError, ValueError) as e:
        return f"does not parse: {e.__class__.__name__}"
    for node in ast.walk(tree):
        if isinstance(node, BANNED_NODES):
            return f"{type(node).__name__} is not allowed"
        if isinstance(node, ast.Attribute) and (node.attr.startswith("_") or node.attr in BANNED_ATTRS):
            return f"attribute .{node.attr} is not allowed"
        if isinstance(node, ast.Name) and node.id.startswith("__"):
            return f"name {node.id} is not allowed"
        if isinstance(node, ast.Name) and node.id in {"open", "eval", "exec", "compile", "getattr", "setattr",
                                                       "globals", "vars", "input", "breakpoint", "type"}:
            return f"{node.id}() is not allowed"
    return None


def run(source: str, tests: str, timeout: float = 6.0) -> list[dict]:
    for code in (source, tests):
        why = unsafe_reason(code)
        if why:
            return [{"name": "safety", "ok": False, "kind": "unsafe", "detail": why}]
    payload = json.dumps({"source": source, "tests": tests, "builtins": ALLOWED_BUILTINS})
    try:
        p = subprocess.run([sys.executable, "-I", "-S", "-c", _RUNNER], input=payload, capture_output=True,
                           text=True, timeout=timeout, env={})
        out = json.loads(p.stdout)
    except (subprocess.TimeoutExpired, ValueError):
        return [{"name": "run", "ok": False, "kind": "error", "detail": "killed: time or memory limit"}]
    return out or [{"name": "run", "ok": False, "kind": "error", "detail": "no test_ function ran"}]


def passed(results: list[dict]) -> bool:
    return bool(results) and all(r["ok"] for r in results)
