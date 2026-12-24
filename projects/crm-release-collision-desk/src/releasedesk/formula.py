"""One small parser for the two condition languages in play: Salesforce formulas and Power Automate expressions."""

import re


class Unsupported(ValueError):
    """The text uses something this reader does not know, so the result must not be called checked."""


TOKEN = re.compile(
    r"""\s*(?:(?P<num>-?\d+(?:\.\d+)?)|(?P<sq>'(?:[^']|'')*')|(?P<dq>"(?:[^"\\]|\\.)*")|(?P<id>[$A-Za-z_][\w.]*)"""
    r"""|(?P<op>\?\[|<>|!=|>=|<=|&&|\|\||==|[=<>(),\]!]))"""
)
COMPARE = {
    "=": "equals",
    "==": "equals",
    "<>": "differs",
    "!=": "differs",
    ">": "greater",
    ">=": "greaterorequals",
    "<": "less",
    "<=": "lessorequals",
}
KNOWN = {
    "and",
    "or",
    "not",
    "if",
    "equals",
    "differs",
    "greater",
    "greaterorequals",
    "less",
    "lessorequals",
    "ispickval",
    "isblank",
    "isnull",
    "empty",
    "text",
    "ischanged",
    "priorvalue",
    "contains",
    "len",
    "tolower",
    "toupper",
    "concat",
    "coalesce",
}


def _tokens(text: str) -> list[tuple[str, str]]:
    out, at = [], 0
    text = text.strip().removeprefix("@")
    while at < len(text):
        m = TOKEN.match(text, at)
        if not m:
            if not text[at:].strip():
                break
            raise Unsupported(f"cannot read the formula near '{text[at : at + 20].strip()}'")
        out.append((m.lastgroup, m[m.lastgroup]))
        at = m.end()
    return out


def parse(text: str) -> tuple:
    toks = _tokens(text)
    pos = 0

    def peek(value=None):
        kind, v = toks[pos] if pos < len(toks) else ("end", "")
        return kind == "op" and v == value if value else (kind, v)

    def take(value=None):
        nonlocal pos
        kind, v = peek()
        if value and not (kind == "op" and v == value):
            raise Unsupported(f"expected '{value}' and found '{v or 'the end'}'")
        pos += 1
        return kind, v

    def either(depth):
        left = both(depth)
        while peek("||"):
            take()
            left = ("call", "or", [left, both(depth)])
        return left

    def both(depth):
        left = compare(depth)
        while peek("&&"):
            take()
            left = ("call", "and", [left, compare(depth)])
        return left

    def compare(depth):
        left = atom(depth)
        kind, v = peek()
        if kind == "op" and v in COMPARE:
            take()
            return ("call", COMPARE[v], [left, atom(depth)])
        return left

    def atom(depth):
        if depth > 40:
            raise Unsupported("the formula is nested too deeply")
        kind, v = take()
        if kind == "num":
            return ("lit", float(v))
        if kind == "sq":
            return ("lit", v[1:-1].replace("''", "'"))
        if kind == "dq":
            return ("lit", re.sub(r"\\(.)", r"\1", v[1:-1]))
        if kind == "op" and v == "(":
            inner = either(depth + 1)
            take(")")
            return inner
        if kind == "op" and v == "!":
            return ("call", "not", [atom(depth + 1)])
        if kind != "id":
            raise Unsupported(f"cannot read the formula at '{v or 'the end'}'")
        if not peek("("):
            low = v.lower()
            return (
                ("lit", {"true": True, "false": False, "null": None}[low])
                if low in ("true", "false", "null")
                else ("field", v.removeprefix("$Record."))
            )
        take()
        args = []
        while not peek(")"):
            args.append(either(depth + 1))
            if not peek(")"):
                take(",")
        take(")")
        if v in ("triggerOutputs", "triggerBody") and not args and peek("?["):
            take()
            kind, name = take()
            if kind != "sq":
                raise Unsupported("a trigger value without a name")
            take("]")
            return ("field", name[1:-1].removeprefix("body/"))
        if v.lower() not in KNOWN:
            raise Unsupported(f"the function {v} is not supported here")
        return ("call", v.lower(), args)

    tree = either(0)
    if pos != len(toks):
        raise Unsupported(f"cannot read the formula after '{toks[pos - 1][1]}'")
    return tree


def _same(a, b) -> bool:
    blank = (None, "")
    return a == b if type(a) is type(b) else (a in blank and b in blank)


def _number(v) -> float:
    return float(v) if isinstance(v, int | float) and not isinstance(v, bool) else 0.0


def evaluate(tree: tuple, now: dict, before: dict):
    kind = tree[0]
    if kind == "lit":
        return tree[1]
    if kind == "field":
        return now.get(tree[1], "")
    _, name, args = tree

    def value(i):
        if i >= len(args):
            raise Unsupported(f"{name} has too few values")
        return evaluate(args[i], now, before)

    if name == "and":
        return all(bool(value(i)) for i in range(len(args)))
    if name == "or":
        return any(bool(value(i)) for i in range(len(args)))
    if name == "not":
        return not value(0)
    if name == "if":
        return value(1) if value(0) else value(2)
    if name in ("equals", "ispickval"):
        return _same(value(0), value(1))
    if name == "differs":
        return not _same(value(0), value(1))
    if name in ("greater", "greaterorequals", "less", "lessorequals"):
        a, b = _number(value(0)), _number(value(1))
        return {"greater": a > b, "greaterorequals": a >= b, "less": a < b, "lessorequals": a <= b}[name]
    if name in ("isblank", "isnull", "empty"):
        return value(0) in (None, "")
    if name in ("ischanged", "priorvalue"):
        if not args or args[0][0] != "field":
            raise Unsupported(f"{name} needs a field")
        old = before.get(args[0][1], "")
        return old if name == "priorvalue" else not _same(old, value(0))
    if name == "contains":
        return str(value(1)) in str(value(0))
    if name == "coalesce":
        return next((v for i in range(len(args)) if (v := value(i)) is not None), None)
    text = [show(value(i)) for i in range(len(args))]
    return {
        "text": "".join(text),
        "concat": "".join(text),
        "len": float(len("".join(text))),
        "tolower": "".join(text).lower(),
        "toupper": "".join(text).upper(),
    }[name]


def show(v) -> str:
    if v is None:
        return ""
    if isinstance(v, bool):
        return str(v).lower()
    return f"{v:g}" if isinstance(v, float) else str(v)


def literals(tree: tuple) -> list[tuple[str, str]]:
    """Each text a field is compared with: what breaks without an error when a picklist value is renamed."""
    if tree[0] != "call":
        return []
    out = [x for a in tree[2] for x in literals(a)]
    if tree[1] in ("equals", "differs", "ispickval") and len(tree[2]) == 2:
        pair = {a[0]: a[1] for a in tree[2]}
        if "field" in pair and isinstance(pair.get("lit"), str):
            out.append((pair["field"], pair["lit"]))
    return out


def fields(tree: tuple) -> list[str]:
    if tree[0] == "field":
        return [tree[1]]
    return [f for a in tree[2] for f in fields(a)] if tree[0] == "call" else []
