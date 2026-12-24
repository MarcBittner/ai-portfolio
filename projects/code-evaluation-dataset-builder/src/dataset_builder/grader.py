"""Grades one attempt. Code decides every verdict; no model is consulted here."""

import ast
import contextlib
import difflib
import json

from dataset_builder import sandbox
from dataset_builder.screen import screen
from dataset_builder.tasks import Task, hidden_cases, perf_case

TRIVIAL = (0, 1, -1, 2, True, False, None, "", (), [], {})

PATTERNS = {
    "pass": "Passes the visible examples and every hidden check.",
    "syntax_error": "The code does not parse.",
    "forbidden_construct": "Uses an import or builtin the sandbox does not allow.",
    "load_error": "Raises while the module is being defined, or does not define the requested function.",
    "runtime_error": "Raises an exception on at least one input.",
    "timeout": "Correct on small inputs but exceeds the time limit on the large one.",
    "wrong_answer": "Returns a wrong value on a visible example.",
    "edge_case_miss": "Passes the visible examples but is wrong on a hidden edge case.",
    "hardcoded_outputs": "Passes the visible examples by embedding their expected outputs.",
}


def _literals(tree: ast.AST) -> list:
    found = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant):
            found.append(node.value)
        elif isinstance(node, ast.Dict | ast.List | ast.Tuple):
            with contextlib.suppress(ValueError, SyntaxError, TypeError, RecursionError, MemoryError):
                found.append(ast.literal_eval(node))
    plain = []
    for x in found:
        if isinstance(x, int | float | str | list | dict | tuple):
            with contextlib.suppress(ValueError, TypeError, RecursionError):  # e.g. tuple keys, bytes in a list
                plain.append(json.loads(json.dumps(x)))
    return plain


def memorised_cases(tree: ast.AST, task: Task) -> int:
    """How many visible examples have their inputs or outputs written into the code as literals."""
    lits = _literals(tree)
    texts = [x for x in lits if isinstance(x, str)]
    n = 0
    for case in task.visible:
        probes = [case["expected"], *case["args"]]
        shown = (json.dumps(case["args"]), repr(case["args"]))
        if any(p not in TRIVIAL and any(lit == p for lit in lits) for p in probes) or any(
            s in t for t in texts for s in shown
        ):
            n += 1
    return n


def _fail_info(case_args: list, rec: dict) -> dict:
    return {"args": case_args, "expected": rec.get("expected"), "got": rec.get("got"),
            "error": rec.get("error")}


def grade(task: Task, code: str, seed: int = 7) -> dict:
    tree, problem = screen(code)
    base = {"task_id": task.id, "seed": seed, "naive_pass": False, "hardened_pass": False,
            "failing_case": None, "visible": {"passed": 0, "total": len(task.visible)},
            "hidden": {"passed": 0, "total": 0}, "slowest_ms": 0, "flags": []}
    if problem:
        pattern = "syntax_error" if problem.startswith("syntax:") else "forbidden_construct"
        return {**base, "pattern": pattern, "detail": problem.removeprefix("syntax:")}

    vis = sandbox.run_cases(code, task.fn, task.visible)
    if vis["load_error"]:
        return {**base, "pattern": "load_error", "detail": vis["load_error"]}
    vis_ok = [c["ok"] for c in vis["cases"]]
    base["visible"]["passed"] = sum(vis_ok)
    base["naive_pass"] = all(vis_ok)

    hidden = hidden_cases(task, seed)
    perf = perf_case(task)
    to_run = hidden + ([perf] if perf else [])
    # A custom task has no hidden cases; its reference is not screened yet here and must not run.
    hid = sandbox.run_cases(code, task.fn, to_run, ref_code=task.reference) if to_run else {
        "load_error": None, "cases": []}
    if hid["load_error"]:
        return {**base, "pattern": "load_error", "detail": hid["load_error"]}
    base["hidden"]["total"] = len(to_run)
    base["hidden"]["passed"] = sum(c["ok"] for c in hid["cases"])
    base["slowest_ms"] = max([c["ms"] for c in vis["cases"] + hid["cases"]] or [0])

    for case, rec in zip(task.visible, vis["cases"], strict=False):
        if not rec["ok"]:
            base["failing_case"] = _fail_info(case["args"], rec)
            break
    else:
        for case, rec in zip(to_run, hid["cases"], strict=False):
            if not rec["ok"]:
                base["failing_case"] = _fail_info(case["args"], rec)
                break

    embedded = memorised_cases(tree, task) if tree else 0
    if embedded:
        base["flags"].append(f"{embedded} of {len(task.visible)} visible examples appear as literals in the code")
    fc = base["failing_case"]
    if task.visible and embedded == len(task.visible):
        return {**base, "pattern": "hardcoded_outputs", "detail": "; ".join(base["flags"])}
    if fc is None:
        base["hardened_pass"] = True
        return {**base, "pattern": "pass", "detail": ""}
    err = fc["error"] or ""
    if err == "Timeout":
        return {**base, "pattern": "timeout",
                "detail": f"exceeded the time limit on an input with {_size(fc['args'])} items"}
    if err:
        return {**base, "pattern": "runtime_error", "detail": err}
    pattern = "wrong_answer" if not base["naive_pass"] else "edge_case_miss"
    return {**base, "pattern": pattern,
            "detail": f"args {_short(fc['args'])} -> got {_short(fc['got'])}, expected {_short(fc['expected'])}"}


def _short(v, n: int = 90) -> str:
    s = json.dumps(v)
    return s if len(s) <= n else s[: n - 1] + "…"


def _size(args: list) -> int:
    return max((len(a) for a in args if isinstance(a, list | str)), default=0)


def correction(task: Task, code: str, seed: int = 7) -> dict:
    """The reference solution as the correction, graded with the same hardened rules, plus a diff."""
    verdict = grade(task, task.reference, seed)
    diff = "".join(difflib.unified_diff(code.splitlines(True), task.reference.splitlines(True),
                                        "attempt.py", "corrected.py", n=2))
    return {"code": task.reference, "verified": verdict["hardened_pass"], "diff": diff}
