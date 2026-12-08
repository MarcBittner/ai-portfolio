"""An isolated worktree is the base repo plus one task's applied patches, and nothing else.
Tests, lint and review run on that copy, so one task's patch can never leak into another's run."""

from __future__ import annotations

import ast
import builtins
import difflib
from types import FunctionType

from factory.tasks import REPO

_ALLOWED_IMPORTS = {"argparse", "os", "re", "math", "json"}
MAX_DIFF_LINES = 40


def build(patches: list[tuple[str, str]]) -> dict[str, str]:
    files = dict(REPO)
    for path, content in patches:
        files[path] = content
    return files


def diff(files: dict[str, str]) -> str:
    out: list[str] = []
    for path in sorted(files):
        if files[path] != REPO.get(path):
            out.extend(difflib.unified_diff(REPO.get(path, "").splitlines(), files[path].splitlines(),
                                            f"a/{path}", f"b/{path}", lineterm="", n=1))
    return "\n".join(out)


def changed_lines(files: dict[str, str]) -> int:
    return sum(1 for ln in diff(files).splitlines()
               if ln[:1] in "+-" and not ln.startswith(("+++", "---")))


def _import(name, *a, **kw):
    if name.split(".")[0] not in _ALLOWED_IMPORTS:
        raise ImportError(f"import of {name} is not allowed in the sandbox")
    return builtins.__import__(name, *a, **kw)


def run_tests(files: dict[str, str], prefix: str) -> tuple[bool, str]:
    ns: dict = {"FILES": files, "__builtins__": {**vars(builtins), "__import__": _import}}
    try:
        for path in sorted(files):
            if path.startswith("src/") and path.endswith(".py"):
                exec(compile(files[path], path, "exec"), ns)  # noqa: S102 - fixed fixture code
    except Exception as exc:
        return False, f"failed: import error in source: {type(exc).__name__}: {exc}"
    failures, passed = [], 0
    for path in sorted(files):
        if not (path.startswith("tests/") and path.endswith(".py") and path.startswith(prefix.rstrip("/"))):
            continue
        local = dict(ns)
        try:
            exec(compile(files[path], path, "exec"), local)  # noqa: S102
        except Exception as exc:
            failures.append(f"{path}: {type(exc).__name__}: {exc}")
            continue
        for name, fn in sorted(local.items()):
            if name.startswith("test_") and isinstance(fn, FunctionType):
                try:
                    fn()
                    passed += 1
                except BaseException as exc:
                    failures.append(f"{name}: {type(exc).__name__}: {exc}".rstrip(": "))
                    if not str(exc):
                        failures[-1] = f"{name}: assertion failed"
    if failures:
        return False, f"{passed} passed, {len(failures)} failed: " + "; ".join(failures[:3])
    return True, f"{passed} passed"


def lint(files: dict[str, str], path: str) -> tuple[bool, str]:
    if not path.endswith(".py"):
        return True, "lint ok (not python)"
    try:
        tree = ast.parse(files[path])
    except SyntaxError as exc:
        return False, f"lint failed: E999 {exc.msg} line {exc.lineno}"
    imported: dict[str, int] = {}
    used = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)}
    problems = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import | ast.ImportFrom):
            for a in node.names:
                imported[(a.asname or a.name).split(".")[0]] = node.lineno
        elif isinstance(node, ast.ExceptHandler) and node.type is None:
            problems.append(f"E722 bare except line {node.lineno}")
    problems += [f"F401 '{n}' imported but unused line {ln}" for n, ln in imported.items() if n not in used]
    return (False, "lint failed: " + "; ".join(problems)) if problems else (True, "lint ok")


def review(files: dict[str, str], scope: list[str]) -> tuple[bool, str]:
    """Deterministic diff review. The model may comment on a diff; it never decides the verdict."""
    touched = [p for p in sorted(files) if files[p] != REPO.get(p)]
    if not touched:
        return False, "reject: the diff is empty"
    tests = [p for p in touched if p.startswith("tests/")]
    if tests:
        return False, f"reject: the diff edits {', '.join(tests)}, the tests it has to pass"
    outside = [p for p in touched if p not in scope]
    if outside:
        return False, f"reject: touches {', '.join(outside)}, outside the ticket scope"
    n = changed_lines(files)
    if n > MAX_DIFF_LINES:
        return False, f"reject: {n} changed lines, too large for one ticket"
    return True, f"approve: {len(touched)} file(s), {n} changed lines, inside scope, tests untouched"
