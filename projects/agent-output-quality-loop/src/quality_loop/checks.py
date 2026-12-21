"""Shared static checks. The same functions grade agent output and review a human's snippet."""
from __future__ import annotations

import ast
import re

MONEY_NAME = re.compile(r"cents|amount|balance|price|total|fee", re.I)
SENSITIVE = re.compile(r"pan|card|ssn|password|token", re.I)
SECRET_NAME = re.compile(r"secret|api_?key|password|token", re.I)


def _names(node: ast.AST) -> list[str]:
    return [n.id for n in ast.walk(node) if isinstance(n, ast.Name)]


def run_checks(source: str) -> list[dict]:
    try:
        tree = ast.parse(source)
    except SyntaxError as e:
        return [{"check": "syntax", "line": e.lineno or 1, "say": f"This does not parse: {e.msg}. Fix that first so the other checks can run."}]
    out: list[dict] = []
    for node in ast.walk(tree):
        line = getattr(node, "lineno", 1)
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Div) and any(MONEY_NAME.search(n) for n in _names(node)):
            out.append({"check": "float-money", "line": line, "say": "True division on a money value gives a float. Use integer cents and divmod, then decide who gets the remainder."})
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "float" and any(MONEY_NAME.search(n) for n in _names(node)):
            out.append({"check": "float-money", "line": line, "say": "float() on a money value loses cents. Keep integer cents end to end."})
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in {"print", "log"}:
            if any(SENSITIVE.search(n) for a in node.args for n in _names(a)):
                out.append({"check": "log-sensitive", "line": line, "say": "A card or credential value reaches a log call. Log the last four digits or an id instead."})
        if isinstance(node, ast.ExceptHandler) and node.type is None:
            out.append({"check": "bare-except", "line": line, "say": "A bare except hides payment failures. Catch the specific error and let the rest surface."})
        if isinstance(node, ast.Assign) and isinstance(node.value, ast.Constant) and isinstance(node.value.value, str) and len(node.value.value) >= 8:
            if any(isinstance(t, ast.Name) and SECRET_NAME.search(t.id) for t in node.targets):
                out.append({"check": "hardcoded-secret", "line": line, "say": "A secret is written into the source. Read it from the environment and rotate this one."})
    return out
