"""Four deterministic, side-effect-free tools the evaluated agent can call.

Ported in-process from agent-sandbox. Each tool has two description variants
(``terse`` and ``rich``): the description is part of the agent's prompt, so it is
an evaluated axis. Results are bare strings so they can be chained.
"""

import ast
import operator
import re
from datetime import datetime

_OPS = {
    ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
    ast.Div: operator.truediv, ast.Pow: operator.pow, ast.Mod: operator.mod,
    ast.USub: operator.neg, ast.UAdd: operator.pos,
}


class ToolError(ValueError):
    """Raised when a tool is given input it cannot safely handle."""


def calculator(expression: str) -> str:
    expr = str(expression).replace("^", "**").strip()
    if len(expr) > 200:
        raise ToolError("expression too long")

    def _eval(node: ast.AST) -> float:
        if isinstance(node, ast.Expression):
            return _eval(node.body)
        if isinstance(node, ast.Constant) and type(node.value) in (int, float):
            return node.value
        if isinstance(node, ast.BinOp) and type(node.op) in _OPS:
            left, right = _eval(node.left), _eval(node.right)
            if isinstance(node.op, ast.Pow) and abs(right) > 1000:
                raise ToolError("result too large")
            return _OPS[type(node.op)](left, right)
        if isinstance(node, ast.UnaryOp) and type(node.op) in _OPS:
            return _OPS[type(node.op)](_eval(node.operand))
        raise ToolError(f"unsupported expression: {expression!r}")

    try:
        result = _eval(ast.parse(expr, mode="eval"))
        float(result)
    except OverflowError as exc:
        raise ToolError("result too large") from exc
    except (SyntaxError, TypeError, ZeroDivisionError, ValueError, RecursionError) as exc:
        raise ToolError(f"cannot evaluate {str(expression)[:60]!r}") from exc
    return str(int(result)) if float(result).is_integer() else str(round(result, 6))


_UNITS = {
    "m": 1.0, "km": 1000.0, "cm": 0.01, "mm": 0.001, "mi": 1609.344,
    "ft": 0.3048, "in": 0.0254, "yd": 0.9144,
    "kg": 1.0, "g": 0.001, "lb": 0.453592, "oz": 0.0283495,
}
_DIMENSION = {u: "length" for u in ("m", "km", "cm", "mm", "mi", "ft", "in", "yd")}
_DIMENSION.update({u: "mass" for u in ("kg", "g", "lb", "oz")})
_ALIASES = {
    "meter": "m", "meters": "m", "metre": "m", "metres": "m", "kilometer": "km",
    "kilometers": "km", "mile": "mi", "miles": "mi", "foot": "ft", "feet": "ft",
    "inch": "in", "inches": "in", "yard": "yd", "yards": "yd", "centimeter": "cm",
    "centimeters": "cm", "millimeter": "mm", "millimeters": "mm", "kilogram": "kg",
    "kilograms": "kg", "gram": "g", "grams": "g", "pound": "lb", "pounds": "lb",
    "ounce": "oz", "ounces": "oz", "celsius": "c", "fahrenheit": "f", "kelvin": "k",
}


def _canon(unit: str) -> str:
    u = str(unit).lower().strip()
    return _ALIASES.get(u, u)


def convert(value: float, from_unit: str, to_unit: str) -> str:
    try:
        value = float(value)
    except (TypeError, ValueError) as exc:
        raise ToolError("value must be a number") from exc
    src, dst = _canon(from_unit), _canon(to_unit)
    if {src, dst} <= {"c", "f", "k"}:
        celsius = {"c": value, "f": (value - 32) * 5 / 9, "k": value - 273.15}[src]
        out = {"c": celsius, "f": celsius * 9 / 5 + 32, "k": celsius + 273.15}[dst]
        return f"{round(out, 4)} {dst}"
    if src in _UNITS and dst in _UNITS and _DIMENSION[src] == _DIMENSION[dst]:
        return f"{round(value * _UNITS[src] / _UNITS[dst], 6)} {dst}"
    raise ToolError(f"cannot convert {str(from_unit)[:20]!r} to {str(to_unit)[:20]!r}")


def date_diff(start: str, end: str) -> str:
    try:
        d1 = datetime.strptime(str(start).strip(), "%Y-%m-%d")
        d2 = datetime.strptime(str(end).strip(), "%Y-%m-%d")
    except ValueError as exc:
        raise ToolError("dates must be YYYY-MM-DD") from exc
    return str(abs((d2 - d1).days))


KB = (
    "Tower Arden is 324 meters tall.",
    "Mount Kelso rises 2850 meters above sea level.",
    "Brindle Bridge is 1.2 kilometers long.",
    "Quillon Labs was founded on 2019-03-14.",
    "The Halden project launched on 2021-09-01.",
    "The standard shipping fee is 12 dollars per parcel.",
    "A standard parcel weighs 2.5 kilograms.",
    "The Harbor ferry crosses the bay in 35 minutes.",
    "A ReAct agent interleaves reasoning, tool calls and observations.",
)
NO_MATCH = "No matching entry in the knowledge base."
_WORD = re.compile(r"[a-z0-9]+")
_STOP = frozenset({
    "a", "an", "the", "is", "are", "was", "of", "in", "on", "to", "for", "and", "or",
    "what", "how", "when", "who", "which", "does", "do", "it", "its", "by", "at", "as",
    "be", "with", "that", "this"})


def search(query: str) -> str:
    terms = set(_WORD.findall(str(query).lower())) - _STOP
    best, best_score = None, 0
    for fact in KB:
        score = len(terms & set(_WORD.findall(fact.lower())))
        if score > best_score:
            best, best_score = fact, score
    return best or NO_MATCH


TOOLS = {"calculator": calculator, "convert": convert, "date_diff": date_diff,
         "search": search}
TOOL_NAMES = tuple(TOOLS)

DESCRIPTIONS = {
    "terse": {
        "calculator": "arithmetic",
        "convert": "unit conversion",
        "date_diff": "date difference",
        "search": "knowledge base lookup",
    },
    "rich": {
        "calculator": (
            "calculator(expression: str). Evaluate an arithmetic expression using "
            "+ - * / ^ % and parentheses, e.g. '0.15*240'. Use for any numeric "
            "computation, including percentages. Returns the number as text."),
        "convert": (
            "convert(value: number, from_unit: str, to_unit: str). Convert a value "
            "between units of the same kind: length (m km cm mm mi ft in yd), mass "
            "(kg g lb oz) or temperature (c f k). Returns '<number> <unit>'."),
        "date_diff": (
            "date_diff(start: str, end: str). Whole days between two dates written "
            "YYYY-MM-DD. Use only for date arithmetic, not for other numbers. "
            "Returns the day count as text."),
        "search": (
            "search(query: str). Keyword search over a small fact base (heights, "
            "lengths, dates, fees, weights). Returns the single best-matching fact "
            "sentence, or 'No matching entry' when nothing matches. Use to find a "
            "fact before computing with it."),
    },
}
ARG_NAMES = {"calculator": ("expression",), "convert": ("value", "from_unit", "to_unit"),
             "date_diff": ("start", "end"), "search": ("query",)}


def tool_catalog(style: str) -> str:
    return "\n".join(f"- {n}: {DESCRIPTIONS[style][n]}" for n in TOOL_NAMES)


def exec_tool(name: str, args: object) -> tuple[str, bool]:
    """Run one tool call; never raises. Returns (observation, ok)."""
    fn = TOOLS.get(name) if isinstance(name, str) else None
    if fn is None:
        return f"error: unknown tool {str(name)[:40]!r}", False
    if not isinstance(args, dict) or set(args) != set(ARG_NAMES[name]):
        return f"error: {name} takes {', '.join(ARG_NAMES[name])}", False
    try:
        return fn(**args), True
    except ToolError as exc:
        return f"error: {exc}", False
