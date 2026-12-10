"""Interpreter for the one-line Python expressions an agent proposes.

Model output is untrusted, so it is never passed to eval(): only the node types below run,
with no attribute access beyond a few string methods, no power operator and capped sizes.
"""

import ast
import math
import operator

MAX_SOURCE = 300
MAX_VALUE = 10**12
MAX_LEN = 2000
BUILTINS = {"min": min, "max": max, "round": round, "int": int, "len": len, "sum": sum,
            "abs": abs, "str": str, "float": float, "bool": bool,
            "floor": math.floor, "ceil": math.ceil}
METHODS = {"strip", "lower", "upper", "zfill", "replace", "startswith", "endswith", "casefold"}
BIN = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
       ast.Div: operator.truediv, ast.FloorDiv: operator.floordiv, ast.Mod: operator.mod}
CMP = {ast.Eq: operator.eq, ast.NotEq: operator.ne, ast.Lt: operator.lt, ast.LtE: operator.le,
       ast.Gt: operator.gt, ast.GtE: operator.ge, ast.Is: operator.is_, ast.IsNot: operator.is_not}


class Refused(Exception):
    pass


def _bounded(v):
    if isinstance(v, (int, float)) and abs(v) > MAX_VALUE:
        raise Refused("number too large")
    if isinstance(v, (str, list)) and len(v) > MAX_LEN:
        raise Refused("value too long")
    return v


def evaluate(source: str, env: dict):
    if len(source) > MAX_SOURCE:
        raise Refused("expression too long")
    try:
        tree = ast.parse(source.strip(), mode="eval")
    except (SyntaxError, ValueError, RecursionError) as e:
        raise Refused("not a Python expression") from e

    def run(n):
        if isinstance(n, ast.Constant) and isinstance(n.value, (int, float, str, type(None))):
            return _bounded(n.value)
        if isinstance(n, ast.Name) and n.id in env:
            return env[n.id]
        if isinstance(n, ast.BinOp) and type(n.op) in BIN:
            a, b = run(n.left), run(n.right)
            if isinstance(n.op, ast.Mult) and not all(isinstance(x, (int, float)) for x in (a, b)):
                raise Refused("repetition is not allowed")
            if isinstance(n.op, ast.Mod) and isinstance(a, str):
                raise Refused("string formatting is not allowed")
            return _bounded(BIN[type(n.op)](a, b))
        if isinstance(n, ast.UnaryOp) and isinstance(n.op, (ast.Not, ast.USub)):
            v = run(n.operand)
            return not v if isinstance(n.op, ast.Not) else -v
        if isinstance(n, ast.BoolOp):
            v = None
            for part in n.values:
                v = run(part)
                if bool(v) != isinstance(n.op, ast.And):
                    return v
            return v
        if isinstance(n, ast.Compare) and all(type(o) in CMP for o in n.ops):
            left = run(n.left)
            for op, right_node in zip(n.ops, n.comparators, strict=True):
                right = run(right_node)
                if not CMP[type(op)](left, right):
                    return False
                left = right
            return True
        if isinstance(n, ast.IfExp):
            return run(n.body) if run(n.test) else run(n.orelse)
        if isinstance(n, ast.Call) and not n.keywords:
            args = [run(a) for a in n.args]
            if isinstance(n.func, ast.Name) and n.func.id in BUILTINS:
                return _bounded(BUILTINS[n.func.id](*args))
            if isinstance(n.func, ast.Attribute) and n.func.attr in METHODS:
                target = run(n.func.value)
                if isinstance(target, str):
                    if n.func.attr == "zfill" and (not args or args[0] > MAX_LEN):
                        raise Refused("value too long")
                    return _bounded(getattr(target, n.func.attr)(*args))
        raise Refused(f"{type(n).__name__} is not allowed")

    return run(tree.body)
