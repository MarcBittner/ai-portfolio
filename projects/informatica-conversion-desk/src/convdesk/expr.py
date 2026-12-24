"""The subset of the Informatica expression language the pattern library knows: parse, run, translate."""
import re
from dataclasses import dataclass

TOKEN = re.compile(r"\s*(?:(\d+(?:\.\d+)?)|('(?:[^']|'')*')|([A-Za-z_]\w*)|(\|\||!=|<>|>=|<=|[=<>+\-*/(),]))")
FUNCS = {"IIF": (2, 3), "ISNULL": (1, 1), "UPPER": (1, 1), "LOWER": (1, 1), "LTRIM": (1, 1), "RTRIM": (1, 1)}
LEVELS = [("OR",), ("AND",), ("=", "!=", "<>", ">", "<", ">=", "<="), ("||",), ("+", "-"), ("*", "/")]


class Unsupported(ValueError):
    pass


@dataclass
class Node:
    kind: str
    value: object = None
    args: tuple = ()


def parse(text: str) -> Node:
    tokens, pos = [], 0
    text = text.strip()
    while pos < len(text):
        m = TOKEN.match(text, pos)
        if not m:
            raise Unsupported(f"cannot read the expression at: {text[pos:pos + 20]}")
        num, string, name, op = m.groups()
        if num:
            tokens.append(("num", float(num) if "." in num else int(num)))
        elif string:
            tokens.append(("str", string[1:-1].replace("''", "'")))
        elif name:
            upper = name.upper()
            tokens.append(("op", upper) if upper in ("AND", "OR") else ("name", name))
        else:
            tokens.append(("op", op))
        pos = m.end()

    def peek():
        return tokens[0] if tokens else ("end", None)

    def take(op=None):
        tok = tokens.pop(0) if tokens else ("end", None)
        if op and tok != ("op", op):
            raise Unsupported(f"expected {op}")
        return tok

    def level(i):
        if i == len(LEVELS):
            return atom()
        node = level(i + 1)
        while peek()[0] == "op" and peek()[1] in LEVELS[i]:
            op = take()[1]
            node = Node("op", op, (node, level(i + 1)))
        return node

    def atom():
        kind, value = take()
        if kind in ("num", "str"):
            return Node(kind, value)
        if kind == "name" and peek() == ("op", "("):
            fn = value.upper()
            if fn not in FUNCS:
                raise Unsupported(f"{fn} is not in the pattern library")
            take("(")
            args = [level(0)]
            while peek() == ("op", ","):
                take()
                args.append(level(0))
            take(")")
            low, high = FUNCS[fn]
            if not low <= len(args) <= high:
                raise Unsupported(f"{fn} takes {low} to {high} arguments")
            return Node("call", fn, tuple(args))
        if kind == "name":
            return Node("col", value)
        if (kind, value) == ("op", "("):
            node = level(0)
            take(")")
            return node
        raise Unsupported("the expression ends early or has a stray symbol")

    if len(tokens) > 200:
        raise Unsupported("expression too long")
    node = level(0)
    if tokens:
        raise Unsupported("unexpected text after the expression")
    return node


def columns(node: Node) -> set:
    if node.kind == "col":
        return {node.value}
    return set().union(*[columns(a) for a in node.args]) if node.args else set()


def _is_text(node: Node, text_cols: set) -> bool:
    if node.kind == "str" or (node.kind == "col" and node.value in text_cols):
        return True
    if node.kind == "op":
        return node.value == "||"
    if node.kind == "call":
        if node.value == "IIF":
            return _is_text(node.args[1], text_cols)
        return node.value in ("UPPER", "LOWER", "LTRIM", "RTRIM")
    return False


def run(node: Node, row: dict, text_cols: set):
    """Informatica behaviour: NULL drops out of ||, and IIF with no third argument gives 0 or ''."""
    k, v = node.kind, node.value
    if k in ("num", "str"):
        return v
    if k == "col":
        return row[v]
    if k == "call":
        if v == "IIF":
            if run(node.args[0], row, text_cols):
                return run(node.args[1], row, text_cols)
            if len(node.args) == 3:
                return run(node.args[2], row, text_cols)
            return "" if _is_text(node.args[1], text_cols) else 0
        a = run(node.args[0], row, text_cols)
        if v == "ISNULL":
            return a is None
        if a is None:
            return None
        return {"UPPER": str.upper, "LOWER": str.lower, "LTRIM": lambda s: s.lstrip(" "),
                "RTRIM": lambda s: s.rstrip(" ")}[v](a)
    a, b = (run(x, row, text_cols) for x in node.args)
    if v == "||":
        return None if a is None and b is None else f"{'' if a is None else a}{'' if b is None else b}"
    if v == "AND":
        return False if a is False or b is False else (None if a is None or b is None else True)
    if v == "OR":
        return True if a is True or b is True else (None if a is None or b is None else False)
    if a is None or b is None:
        return None
    ops = {"=": lambda: a == b, "!=": lambda: a != b, "<>": lambda: a != b, ">": lambda: a > b, "<": lambda: a < b,
           ">=": lambda: a >= b, "<=": lambda: a <= b, "+": lambda: a + b, "-": lambda: a - b, "*": lambda: a * b,
           "/": lambda: a / b if b else None}
    return ops[v]()


def sql(node: Node, names: dict, text_cols: set, rules: set) -> str:
    k, v = node.kind, node.value
    if k == "num":
        return str(v)
    if k == "str":
        return "'" + v.replace("'", "''") + "'"
    if k == "col":
        return names[v]
    args = [sql(a, names, text_cols, rules) for a in node.args]
    if k == "call":
        if v == "IIF":
            if len(args) == 3:
                return f"IFF({args[0]}, {args[1]}, {args[2]})"
            if "iif-default" in rules:
                default = "''" if _is_text(node.args[1], text_cols) else "0"
                return f"IFF({args[0]}, {args[1]}, {default})"
            return f"CASE WHEN {args[0]} THEN {args[1]} END"
        if v == "ISNULL":
            return f"({args[0]} IS NULL)"
        return f"{v}({args[0]})"
    if v == "||":
        if "null-concat" in rules:
            parts = [f"COALESCE({sql(a, names, text_cols, rules)}, '')" for a in _chain(node)]
            return f"NULLIF({' || '.join(parts)}, '')"
        return f"{args[0]} || {args[1]}"
    return f"({args[0]} {'<>' if v == '!=' else v} {args[1]})"


def _chain(node: Node) -> list:
    if node.kind == "op" and node.value == "||":
        return _chain(node.args[0]) + _chain(node.args[1])
    return [node]
