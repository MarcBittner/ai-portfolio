"""Interpreter for the small COBOL subset the sample programs use, plus rule extraction.

Storage follows COBOL: a result is cut to the target PIC's decimal places unless ROUNDED, and high-order digits drop.
"""

from __future__ import annotations

import ast
import itertools
import re
from dataclasses import dataclass, field
from decimal import ROUND_DOWN, ROUND_HALF_UP, Decimal
from functools import lru_cache


@dataclass
class Pic:
    text: bool
    ints: int = 0
    places: int = 0
    value: str | None = None


@dataclass
class Stmt:
    line: int
    kind: str  # assign | if
    target: str = ""
    expr: str = ""
    rounded: bool = False
    body: list = field(default_factory=list)
    other: list = field(default_factory=list)


def _digits(spec: str) -> int:
    return sum(int(n or 1) for n in re.findall(r"9(?:\((\d+)\))?", spec))


def _name(n: str) -> str:
    return n.lower().replace("-", "_")


def _py(expr: str) -> str:
    out = []
    for tok in re.findall(r'"[^"]*"|\d*\.\d+|\d+|[A-Z][A-Z0-9-]*|>=|<=|[-+*/()<>=]', expr):
        if tok in ("AND", "OR"):
            out.append(tok.lower())
        elif tok == "=":
            out.append("==")
        elif tok[0].isalpha():
            out.append(_name(tok))
        else:
            out.append(tok)
    return " ".join(out)


@lru_cache(maxsize=32)
def parse(source: str) -> tuple[dict, list]:
    fields: dict[str, Pic] = {}
    root: list[Stmt] = []
    stack: list[list] = [root]
    opened: list[Stmt] = []
    for no, raw in enumerate(source.splitlines(), 1):
        line = raw.strip().rstrip(".")
        if not line or line == "PROCEDURE DIVISION":
            continue
        if m := re.fullmatch(r"01\s+([A-Z-]+)\s+PIC\s+(\S+)(?:\s+VALUE\s+(\S+))?", line):
            name, spec, value = m.groups()
            if spec.startswith("X"):
                fields[_name(name)] = Pic(True, value=value)
            else:
                whole, _, frac = spec.partition("V")
                fields[_name(name)] = Pic(False, _digits(whole), _digits(frac), value)
        elif m := re.fullmatch(r"IF (.+)", line):
            s = Stmt(no, "if", expr=_py(m[1]))
            stack[-1].append(s)
            opened.append(s)
            stack.append(s.body)
        elif line == "ELSE":
            stack[-1] = opened[-1].other
        elif line == "END-IF":
            stack.pop()
            opened.pop()
        elif m := re.fullmatch(r"COMPUTE ([A-Z-]+)( ROUNDED)? = (.+)", line):
            stack[-1].append(Stmt(no, "assign", _name(m[1]), _py(m[3]), bool(m[2])))
        elif m := re.fullmatch(r"MOVE (\S+) TO ([A-Z-]+)", line):
            stack[-1].append(Stmt(no, "assign", _name(m[2]), _py(m[1])))
        elif m := re.fullmatch(r"ADD (\S+) TO ([A-Z-]+)", line):
            stack[-1].append(Stmt(no, "assign", _name(m[2]), f"{_name(m[2])} + {_py(m[1])}"))
        elif m := re.fullmatch(r"SUBTRACT (\S+) FROM ([A-Z-]+) GIVING ([A-Z-]+)", line):
            stack[-1].append(Stmt(no, "assign", _name(m[3]), f"{_py(m[2])} - {_py(m[1])}"))
        else:
            raise ValueError(f"line {no}: unsupported statement: {line}")
    if opened:
        raise ValueError("unclosed IF")
    return fields, root


_OPS = {ast.Add: Decimal.__add__, ast.Sub: Decimal.__sub__, ast.Mult: Decimal.__mul__, ast.Div: Decimal.__truediv__}
_CMP = {ast.Eq: lambda a, b: a == b, ast.Gt: lambda a, b: a > b, ast.Lt: lambda a, b: a < b,
        ast.GtE: lambda a, b: a >= b, ast.LtE: lambda a, b: a <= b}


def _eval(node, env):
    if isinstance(node, ast.Constant):
        return node.value if isinstance(node.value, str) else Decimal(str(node.value))
    if isinstance(node, ast.Name):
        return env[node.id]
    if isinstance(node, ast.BinOp):
        return _OPS[type(node.op)](_eval(node.left, env), _eval(node.right, env))
    if isinstance(node, ast.Compare):
        return _CMP[type(node.ops[0])](_eval(node.left, env), _eval(node.comparators[0], env))
    if isinstance(node, ast.BoolOp):
        values = [_eval(v, env) for v in node.values]
        return all(values) if isinstance(node.op, ast.And) else any(values)
    raise ValueError("unsupported expression")


def _store(pic: Pic, value, rounded: bool):
    if pic.text:
        return value
    step = Decimal(1).scaleb(-pic.places)
    q = abs(value).quantize(step, rounding=ROUND_HALF_UP if rounded else ROUND_DOWN)
    return q % (Decimal(10) ** pic.ints) if pic.ints else q % 1


def _run(stmts, fields, env, trace):
    for s in stmts:
        expr = ast.parse(s.expr, mode="eval").body
        if s.kind == "if":
            _run(s.body if _eval(expr, env) else s.other, fields, env, trace)
        else:
            env[s.target] = _store(fields[s.target], _eval(expr, env), s.rounded)
            trace.append(s.line)


def run(program: dict, inputs: dict) -> tuple[Decimal, list]:
    fields, stmts = parse(program["source"])
    env = {n: ("" if p.text else Decimal(p.value or 0)) for n, p in fields.items()}
    for n in program["inputs"]:
        pic = fields[n]
        env[n] = str(inputs[n]) if pic.text else _store(pic, Decimal(str(inputs[n])), False)
    trace: list[int] = []
    _run(stmts, fields, env, trace)
    return env[program["output"]], trace


def walk(stmts, guards=()):
    for s in stmts:
        if s.kind == "if":
            yield from walk(s.body, (*guards, s.expr))
            yield from walk(s.other, (*guards, f"not ({s.expr})"))
        else:
            yield s, guards


def rules(program: dict) -> list[dict]:
    fields, stmts = parse(program["source"])
    out = []
    for i, (s, guards) in enumerate(walk(stmts), 1):
        pic = fields[s.target]
        out.append({"id": f"R{i}", "line": s.line, "when": " and ".join(guards) or "always",
                    "sets": f"{s.target} = {s.expr}",
                    "storage": f"{'rounded' if s.rounded else 'cut'} to {pic.places} decimals"})
    return out


def cases(program: dict, limit: int = 240) -> list[dict]:
    """Boundary inputs: every constant an input is compared with, one step either side."""
    fields, _ = parse(program["source"])
    text = program["source"]
    axes = []
    for n in program["inputs"]:
        cob = n.upper().replace("_", "-")
        found = re.findall(rf'{cob}\s*(?:>=|<=|=|>|<)\s*("[^"]*"|\d+(?:\.\d+)?)', text)
        if fields[n].text:
            values = [v.strip('"') for v in found] + ["Z"]
        else:
            step = Decimal(1).scaleb(-fields[n].places)
            values = []
            for v in found:
                c = Decimal(v)
                values += [str(max(c - step, Decimal(0))), str(c), str(c + step)]
            odd = {0: ["0", "75"], 1: ["33.3", "47.7"], 2: ["333.33", "1234.56", "6789.99", "19.99"]}
            values += odd[min(fields[n].places, 2)]
            values = [v for v in values if Decimal(v) < Decimal(10) ** fields[n].ints]
        axes.append(list(dict.fromkeys(values)))
    product = list(itertools.product(*axes))
    stride = max(1, -(-len(product) // limit))
    return [dict(zip(program["inputs"], row, strict=True)) for row in product[::stride]]
