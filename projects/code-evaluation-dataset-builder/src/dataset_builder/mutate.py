"""Test-strength check: break the reference in small ways and count how many breaks the tests catch."""

import ast
import copy
import time

from dataset_builder import sandbox
from dataset_builder.screen import screen

_SWAPS = {ast.Lt: ast.LtE, ast.LtE: ast.Lt, ast.Gt: ast.GtE, ast.GtE: ast.Gt,
          ast.Eq: ast.NotEq, ast.NotEq: ast.Eq, ast.Add: ast.Sub, ast.Sub: ast.Add,
          ast.And: ast.Or, ast.Or: ast.And}
_NAME_SWAPS = {"max": "min", "min": "max", "any": "all", "all": "any"}
MAX_MUTANTS = 14


def _sites(tree: ast.AST) -> list[tuple[ast.AST, str]]:
    sites = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Compare) and type(node.ops[0]) in _SWAPS:
            sites.append((node, "cmp"))
        elif isinstance(node, ast.BinOp | ast.BoolOp) and type(node.op) in _SWAPS:
            sites.append((node, "op"))
        elif isinstance(node, ast.Constant) and type(node.value) is int:
            sites.append((node, "const"))
        elif isinstance(node, ast.Name) and node.id in _NAME_SWAPS:
            sites.append((node, "name"))
    return sites


def mutants(code: str, deadline: float | None = None) -> list[str]:
    tree, problem = screen(code)
    if problem or tree is None:
        return []
    try:
        return _break(tree, deadline)
    except (RecursionError, ValueError):  # nested too deeply, or a number too long to print
        return []


def _break(tree: ast.Module, deadline: float | None) -> list[str]:
    original = ast.unparse(tree)
    out: list[str] = []
    for i in range(len(_sites(tree))):
        if deadline is not None and time.monotonic() > deadline:
            break
        t = copy.deepcopy(tree)
        node, kind = _sites(t)[i]
        if kind == "const":
            node.value += 1
        elif kind == "name":
            node.id = _NAME_SWAPS[node.id]
        elif kind == "cmp":
            node.ops[0] = _SWAPS[type(node.ops[0])]()
        else:
            node.op = _SWAPS[type(node.op)]()
        text = ast.unparse(ast.fix_missing_locations(t))
        if text != original and text not in out:
            out.append(text)
    step = max(1, len(out) // MAX_MUTANTS)
    return out[::step][:MAX_MUTANTS]


def strength(
    code: str, fn: str, visible: list[dict], hidden: list[dict], ref_code: str, deadline: float | None = None
) -> dict:
    """Kill rate of the visible examples alone vs visible + hidden checks.

    ``left_out`` counts breakages without a result: the run itself failed, or ``deadline`` (monotonic time) came first.
    """
    # Finding the breakages gets half of the time, so that some of them are also tried.
    ms = mutants(code, deadline and (time.monotonic() + deadline) / 2)
    cases = visible + hidden
    results = []
    for m in ms:
        left = None if deadline is None else deadline - time.monotonic()
        if left is not None and left <= 0:
            break
        res = sandbox.run_cases(m, fn, cases, ref_code=ref_code, case_timeout=1.0, wall=left)
        if res["not_run"] or (res["load_error"] or "").startswith("RunnerError"):
            continue
        if res["killed"] and left is not None and left < sandbox.WALL_SECONDS:
            break
        flags = [not c["ok"] for c in res["cases"]] or [True]
        results.append((any(flags[: len(visible)]), any(flags)))
    return {"mutants": len(results), "killed_by_visible": sum(v for v, _ in results),
            "killed_by_all": sum(a for _, a in results), "left_out": len(ms) - len(results)}
