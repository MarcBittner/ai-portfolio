"""Review gate for generated Python: static checks, then parity with the legacy program. Code owns the verdict.

Safety: generated code is only executed after the AST allowlist below passes. It has no loops, no imports, no
attribute access except quantize, every number becomes a bounded Decimal and text cannot be concatenated.
"""

from __future__ import annotations

import ast
from decimal import ROUND_DOWN, ROUND_HALF_EVEN, ROUND_HALF_UP, ROUND_UP, Decimal

from . import cobol

_ALLOWED = (ast.Module, ast.FunctionDef, ast.arguments, ast.arg, ast.Assign, ast.AugAssign, ast.If, ast.Return,
            ast.Expr, ast.Pass, ast.Name, ast.Load, ast.Store, ast.Constant, ast.BinOp, ast.Add, ast.Sub,
            ast.Mult, ast.Div, ast.UnaryOp, ast.USub, ast.Not, ast.BoolOp, ast.And, ast.Or, ast.Compare, ast.Eq,
            ast.NotEq, ast.Gt, ast.Lt, ast.GtE, ast.LtE, ast.In, ast.Tuple, ast.IfExp, ast.Call, ast.Attribute,
            ast.keyword, ast.ImportFrom, ast.alias)
_ROUNDING = {"ROUND_DOWN": ROUND_DOWN, "ROUND_HALF_UP": ROUND_HALF_UP, "ROUND_HALF_EVEN": ROUND_HALF_EVEN,
             "ROUND_UP": ROUND_UP}
_CALLS = {"Decimal", "min", "max"}


class _Text(str):
    def _no(self, *_):
        raise TypeError("text arithmetic is not allowed")

    __add__ = __radd__ = __mul__ = __rmul__ = __mod__ = _no


def static_findings(source: str, program: dict) -> list[dict]:
    def bad(rule, why, line=0):
        return {"rule": rule, "line": line, "why": why}

    if len(source) > 4000:
        return [bad("too-large", "draft is over 4000 characters")]
    try:
        tree = ast.parse(source)
    except (SyntaxError, ValueError, RecursionError) as exc:
        return [bad("syntax", f"does not parse: {getattr(exc, 'msg', exc)}", getattr(exc, "lineno", 0) or 0)]
    out = []
    funcs = [n for n in tree.body if isinstance(n, ast.FunctionDef)]
    if len(funcs) != 1 or funcs[0].name != "run" or [a.arg for a in funcs[0].args.args] != program["inputs"]:
        out.append(bad("signature", f"expected one function run({', '.join(program['inputs'])})"))
    for node in ast.walk(tree):
        line = getattr(node, "lineno", 0)
        if isinstance(node, ast.ImportFrom):
            if node.module != "decimal" or any(a.name not in {"Decimal", *_ROUNDING} or a.asname for a in node.names):
                out.append(bad("unsafe", "only decimal may be imported", line))
        elif not isinstance(node, _ALLOWED):
            out.append(bad("unsafe", f"{type(node).__name__} is not allowed in generated code", line))
        elif isinstance(node, ast.Constant) and isinstance(node.value, float):
            out.append(bad("float-money", f"float literal {node.value} in money arithmetic", line))
        elif isinstance(node, ast.Name) and node.id.startswith("__"):
            out.append(bad("unsafe", "dunder name", line))
        elif isinstance(node, ast.Attribute) and node.attr != "quantize":
            out.append(bad("unsafe", f"attribute .{node.attr} is not allowed", line))
        elif isinstance(node, ast.Call):
            f = node.func
            if not (isinstance(f, ast.Attribute) or isinstance(f, ast.Name) and f.id in _CALLS):
                name = f.id if isinstance(f, ast.Name) else "expression"
                out.append(bad("unsafe", f"call to {name} is not allowed", line))
        elif isinstance(node, ast.FunctionDef) and (node.decorator_list or node.args.defaults or node.returns):
            out.append(bad("unsafe", "decorators, defaults and annotations are not allowed", line))
    return list({(f["rule"], f["line"], f["why"]): f for f in out}.values())


class _Bound(ast.NodeTransformer):
    def visit_Constant(self, node):
        if isinstance(node.value, str):
            return ast.Call(ast.Name("_T", ast.Load()), [node], [])
        if isinstance(node.value, bool) or node.value is None:
            return node
        return ast.Call(ast.Name("_D", ast.Load()), [ast.Constant(str(node.value))], [])


def _compile(source: str):
    tree = ast.parse(source)
    tree.body = [n for n in tree.body if isinstance(n, ast.FunctionDef)]
    tree = ast.fix_missing_locations(_Bound().visit(tree))
    env = {"__builtins__": {}, "Decimal": Decimal, "_D": Decimal, "_T": _Text, "min": min, "max": max, **_ROUNDING}
    exec(compile(tree, "<draft>", "exec"), env)  # noqa: S102 - allowlisted by static_findings
    return env["run"]


def parity(source: str, program: dict) -> dict:
    fields, _ = cobol.parse(program["source"])
    fn = _compile(source)
    mismatches, total, bad = [], 0, 0
    for inputs in cobol.cases(program):
        total += 1
        want, trace = cobol.run(program, inputs)
        try:
            args = [_Text(inputs[n]) if fields[n].text else Decimal(inputs[n]) for n in program["inputs"]]
            got = fn(*args)
            same = Decimal(got) == want
        except Exception as exc:  # any draft failure is a mismatch, never a server error
            got, same = f"{type(exc).__name__}", False
        if not same:
            bad += 1
            if len(mismatches) < 5:
                mismatches.append({"inputs": inputs, "legacy": str(want), "new": str(got), "legacy_lines": trace})
    return {"cases": total, "mismatched": bad, "examples": mismatches}


def review(source: str, program: dict) -> dict:
    findings = static_findings(source, program)
    blocking = [f for f in findings if f["rule"] != "float-money"]
    result = None if blocking else parity(source, program)
    ok = not findings and result is not None and result["mismatched"] == 0
    return {"passed": ok, "findings": findings, "parity": result}


def feedback(report: dict) -> str:
    lines = [f"{f['rule']} line {f['line']}: {f['why']}" for f in report["findings"][:4]]
    for m in (report["parity"] or {}).get("examples", [])[:3]:
        lines.append(f"inputs {m['inputs']}: legacy gives {m['legacy']}, your code gives {m['new']}")
    return "\n".join(lines)
