"""Runs generated Python: AST allowlist first, then a resource-limited subprocess with trimmed builtins.
Line coverage of the module under test is measured while its tests run."""
from __future__ import annotations

import ast
import json
import subprocess
import sys

ALLOWED_BUILTINS = [
    "abs", "all", "any", "bool", "dict", "enumerate", "float", "int", "isinstance", "len", "list", "max", "min",
    "range", "repr", "round", "set", "sorted", "str", "sum", "tuple", "zip", "AssertionError", "ValueError",
    "KeyError", "TypeError", "Exception",
]
# str.format can walk into dunder attributes from inside a string, where the AST check cannot see it
BANNED_ATTRS = {"format", "format_map", "mro"}
BANNED_NAMES = {"open", "eval", "exec", "compile", "getattr", "setattr", "globals", "vars", "input", "breakpoint", "type"}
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
hit = set()
def tracer(frame, event, arg):
    if frame.f_code.co_filename != "<module-under-test>":
        return None
    if event == "line":
        hit.add(frame.f_lineno)
    return tracer
def lines(code):
    found = {n for _, _, n in code.co_lines() if n}
    for c in code.co_consts:
        if hasattr(c, "co_lines"):
            found |= lines(c)
    return found
def fail(name, e):
    kind = "assert" if isinstance(e, AssertionError) else "error"
    return {"name": name, "ok": False, "kind": kind, "detail": (type(e).__name__ + ": " + str(e))[:160]}
tests, calls, executable = [], [], set()
try:
    module = compile(p["source"], "<module-under-test>", "exec")
    executable = lines(module)
    sys.settrace(tracer)
    exec(module, env)
    exec(p["tests"], env)
except Exception as e:
    sys.settrace(None)
    tests.append(fail("load", e))
else:
    for name in [n for n in env if n.startswith("test_")]:
        try:
            env[name]()
            tests.append({"name": name, "ok": True, "kind": "pass", "detail": ""})
        except Exception as e:
            tests.append(fail(name, e))
    sys.settrace(None)
    for fn, args in p["calls"]:
        try:
            calls.append({"ok": True, "value": env[fn](*args)})
        except Exception as e:
            calls.append({"ok": False, "value": (type(e).__name__ + ": " + str(e))[:160]})
json.dump({"tests": tests, "calls": calls, "executable": sorted(executable), "hit": sorted(hit & executable)},
          sys.stdout, default=str)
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
        if isinstance(node, ast.Name) and (node.id.startswith("__") or node.id in BANNED_NAMES):
            return f"name {node.id} is not allowed"
    return None


def _failed(name: str, kind: str, detail: str) -> dict:
    return {"tests": [{"name": name, "ok": False, "kind": kind, "detail": detail}], "calls": [], "coverage": 0, "missed": []}


def run(source: str, tests: str, calls: list | None = None, timeout: float = 6.0) -> dict:
    for code in (source, tests):
        why = unsafe_reason(code)
        if why:
            return _failed("safety", "unsafe", why)
    payload = json.dumps({"source": source, "tests": tests, "calls": calls or [], "builtins": ALLOWED_BUILTINS})
    try:
        p = subprocess.run([sys.executable, "-I", "-S", "-c", _RUNNER], input=payload, capture_output=True,
                           text=True, timeout=timeout, env={})
        out = json.loads(p.stdout)
    except (subprocess.TimeoutExpired, ValueError):
        return _failed("run", "error", "killed: time or memory limit")
    executable, hit = set(out.pop("executable")), set(out.pop("hit"))
    if not out["tests"]:
        out["tests"] = [{"name": "run", "ok": False, "kind": "error", "detail": "no test_ function ran"}]
    out["coverage"] = round(100 * len(hit) / len(executable)) if executable else 0
    out["missed"] = sorted(executable - hit)
    return out


def passed(result: dict) -> bool:
    return bool(result["tests"]) and all(t["ok"] for t in result["tests"])
