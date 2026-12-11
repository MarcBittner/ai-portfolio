"""Every number is an Artifact: value, formula, and the source rows it came from."""

import ast
import operator
from dataclasses import asdict, dataclass, field


@dataclass
class Artifact:
    id: str
    label: str
    value: float
    unit: str
    formula: str
    sources: list = field(default_factory=list)
    notes: list = field(default_factory=list)

    def public(self) -> dict:
        d = asdict(self)
        d["shown"] = fmt(self.value, self.unit)
        return d


def fmt(v: float, unit: str) -> str:
    if unit == "usd":
        return f"${v / 1e6:.2f}M" if abs(v) >= 1e6 else f"${v:,.0f}"
    if unit == "pct":
        return f"{v * 100:.1f}%"
    if unit == "count":
        return f"{v:.0f}"
    return f"{v:g}"


OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv}


def compose(expr: str, arts: dict[str, Artifact]) -> dict:
    """Arithmetic over artifact ids. Nothing else is evaluable: no calls, attributes or names beyond ids."""
    def ev(n):
        if isinstance(n, ast.Expression):
            return ev(n.body)
        if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)):
            return float(n.value)
        if isinstance(n, ast.Name):
            if n.id not in arts:
                raise ValueError(f"unknown artifact '{n.id}'")
            return arts[n.id].value
        if isinstance(n, ast.BinOp) and type(n.op) in OPS:
            return OPS[type(n.op)](ev(n.left), ev(n.right))
        if isinstance(n, ast.UnaryOp) and isinstance(n.op, ast.USub):
            return -ev(n.operand)
        raise ValueError("only + - * / over artifact ids and numbers is allowed")
    if len(expr) > 120:
        raise ValueError("expression too long")
    try:
        tree = ast.parse(expr, mode="eval")
    except SyntaxError as e:
        raise ValueError("not an arithmetic expression") from e
    try:
        v = ev(tree)
    except ZeroDivisionError as e:
        raise ValueError("division by zero") from e
    units = {a.unit for a in arts.values() if a.id in {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)}}
    unit = units.pop() if len(units) == 1 else "number"
    return {"expr": expr, "value": v, "unit": unit, "shown": fmt(v, unit),
            "inputs": sorted(n.id for n in ast.walk(tree) if isinstance(n, ast.Name))}
