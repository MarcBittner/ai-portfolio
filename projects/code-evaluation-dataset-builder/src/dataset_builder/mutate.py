"""Test-strength check: break the reference in small ways and count how many breaks the tests catch."""

import ast
import copy
from concurrent.futures import ThreadPoolExecutor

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


def mutants(code: str) -> list[str]:
    tree, problem = screen(code)
    if problem or tree is None:
        return []
    original = ast.unparse(tree)
    out: list[str] = []
    for i in range(len(_sites(tree))):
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


def strength(code: str, fn: str, visible: list[dict], hidden: list[dict], ref_code: str) -> dict:
    """Kill rate of the visible examples alone vs visible + hidden checks."""
    ms = mutants(code)
    cases = visible + hidden

    def run(m: str) -> tuple[bool, bool]:
        res = sandbox.run_cases(m, fn, cases, ref_code=ref_code, case_timeout=1.0)
        if res["load_error"]:
            return True, True
        flags = [not c["ok"] for c in res["cases"]]
        return any(flags[: len(visible)]), any(flags)

    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(run, ms))
    return {"mutants": len(ms), "killed_by_visible": sum(v for v, _ in results),
            "killed_by_all": sum(a for _, a in results)}
