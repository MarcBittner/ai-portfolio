"""Deterministic acceptance rules. The model proposes; only this module accepts."""
from __future__ import annotations

import ast
import re

from . import sandbox
from .cases import Case


def extract_code(text: str) -> str:
    m = re.search(r"```(?:python)?\s*\n(.*?)(?:```|\Z)", text, re.S)
    body = m.group(1) if m else text
    start = re.search(r"^def ", body, re.M)
    return body[start.start():].rstrip() + "\n" if start else ""


def only_tests(code: str) -> str:
    """Small models often repeat the module above their test; keep just the test functions."""
    try:
        tree = ast.parse(code)
    except (SyntaxError, ValueError):
        return code
    tests = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name.startswith("test_")]
    return "".join(ast.get_source_segment(code, n) + "\n" for n in tests) if tests else code


def _signature(code: str, name: str) -> str | None:
    for node in ast.parse(code).body:
        if isinstance(node, ast.FunctionDef) and node.name == name:
            return ast.dump(node.args)
    return None


def _check(label: str, ok: bool, detail: str = "") -> dict:
    return {"check": label, "ok": ok, "detail": detail}


def judge_test(case: Case, test: str) -> dict:
    """A test is evidence only if it fails on today's code by assertion and agrees with the written rule."""
    why = sandbox.unsafe_reason(test) if test else "no test function in the answer"
    checks = [_check("test is safe to run" if test else "the answer contains a test", why is None, why or "")]
    if why is None:
        tree = ast.parse(test)
        only_tests = all(isinstance(n, ast.FunctionDef) and n.name.startswith("test_") for n in tree.body)
        calls = any(isinstance(n, ast.Call) and getattr(n.func, "id", "") == case.function for n in ast.walk(tree))
        asserts = any(isinstance(n, ast.Assert) for n in ast.walk(tree))
        checks.append(_check(f"defines only tests that call {case.function}", only_tests and calls and asserts))
        if checks[-1]["ok"]:
            now = sandbox.run(case.source, test)
            failed = any(r["kind"] == "assert" for r in now) and not any(r["kind"] in ("error", "unsafe") for r in now)
            checks.append(_check("fails on the current code", failed, "; ".join(r["detail"] for r in now if not r["ok"])))
            spec = sandbox.run(case.reference, test)
            checks.append(_check("agrees with the written rule", sandbox.passed(spec),
                                 "; ".join(r["detail"] for r in spec if not r["ok"])))
    return {"ok": all(c["ok"] for c in checks), "checks": checks}


def judge_patch(case: Case, patch: str, test: str) -> dict:
    why = sandbox.unsafe_reason(patch) if patch else "no function in the answer"
    checks = [_check("patch is safe to run", why is None, why or "")]
    if why is None:
        body = ast.parse(patch).body
        one = len(body) == 1 and isinstance(body[0], ast.FunctionDef) and body[0].name == case.function
        same = one and _signature(patch, case.function) == _signature(case.source, case.function)
        checks.append(_check("changes only this function, same signature", bool(same)))
        if same:
            for label, tests in (("new test now passes", test), ("existing tests still pass", case.existing_tests),
                                 ("held-out invariant sweep passes", case.invariants)):
                res = sandbox.run(patch, tests)
                # the model never sees the sweep, so its failure text is not echoed back
                detail = "" if label.startswith("held-out") else "; ".join(r["detail"] for r in res if not r["ok"])
                checks.append(_check(label, sandbox.passed(res), detail))
    return {"ok": all(c["ok"] for c in checks), "checks": checks}
