"""The subset of Liquid the portal pages use. Every output is HTML-escaped."""
import html
import re

TOKEN = re.compile(r"(\{\{.*?\}\}|\{%.*?%\})", re.S)


def lookup(expr, ctx):
    expr = expr.strip()
    if expr[:1] in "'\"":
        return expr[1:-1]
    if re.fullmatch(r"-?\d+", expr):
        return int(expr)
    if expr in ("true", "false", "nil"):
        return {"true": True, "false": False, "nil": None}[expr]
    value = ctx
    for part in expr.split("."):
        if part == "size" and isinstance(value, (list, str)):
            value = len(value)
        elif isinstance(value, dict):
            value = value.get(part)
        else:
            return None
    return value


FILTERS = {
    "money": lambda v, a: f"${v:,.2f}" if isinstance(v, (int, float)) else "",
    "default": lambda v, a: a if v in (None, "", False) else v,
    "downcase": lambda v, a: str(v).lower(),
    "slug": lambda v, a: str(v).lower().replace(" ", "-"),
}


def output(expr, ctx):
    head, *filters = expr.split("|")
    value = lookup(head, ctx)
    for f in filters:
        name, _, arg = f.partition(":")
        value = FILTERS[name.strip()](value, lookup(arg, ctx) if arg else None)
    return "" if value is None else html.escape(str(value))


def truth(expr, ctx):
    if " or " in expr:
        return any(truth(p, ctx) for p in expr.split(" or "))
    if " and " in expr:
        return all(truth(p, ctx) for p in expr.split(" and "))
    m = re.fullmatch(r"(.+?)\s*(==|!=|>|<)\s*(.+)", expr.strip())
    if not m:
        return lookup(expr, ctx) not in (None, False)
    left, op, right = lookup(m[1], ctx), m[2], lookup(m[3], ctx)
    if op in ("==", "!="):
        return (left == right) is (op == "==")
    if left is None or right is None:
        return False
    return left > right if op == ">" else left < right


def parse(tokens, stop=()):
    nodes = []
    while tokens:
        t = tokens.pop(0)
        if t.startswith("{{"):
            nodes.append(("out", t[2:-2]))
        elif t.startswith("{%"):
            word, _, rest = t[2:-2].strip().partition(" ")
            if word in stop:
                return nodes, word, rest
            if word == "for":
                var, _, seq = rest.partition(" in ")
                body, end, _ = parse(tokens, ("else", "endfor"))
                empty = parse(tokens, ("endfor",))[0] if end == "else" else []
                nodes.append(("for", var.strip(), seq, body, empty))
            elif word == "if":
                branches, cond = [], rest
                while True:
                    body, end, nxt = parse(tokens, ("elsif", "else", "endif"))
                    branches.append((cond, body))
                    if end == "endif":
                        break
                    cond = nxt if end == "elsif" else "true"
                nodes.append(("if", branches))
            else:
                raise ValueError(f"unknown Liquid tag: {word}")
        else:
            nodes.append(("text", t))
    if stop:
        raise ValueError(f"missing {stop[-1]}")
    return nodes, None, None


def walk(nodes, ctx, out):
    for node in nodes:
        if node[0] == "text":
            out.append(node[1])
        elif node[0] == "out":
            out.append(output(node[1], ctx))
        elif node[0] == "for":
            _, var, seq, body, empty = node
            items = lookup(seq, ctx) or []
            for item in items:
                walk(body, {**ctx, var: item}, out)
            if not items:
                walk(empty, ctx, out)
        else:
            for cond, body in node[1]:
                if truth(cond, ctx):
                    walk(body, ctx, out)
                    break


def render(source, ctx):
    out = []
    walk(parse([t for t in TOKEN.split(source) if t])[0], ctx, out)
    return "".join(out)
