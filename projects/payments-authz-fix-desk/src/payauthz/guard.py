"""The pull-request check. It parses a handler and never runs it."""
import ast

RULES = ["Do not read a record by a request id with db[...]; use authkit.load.",
         "A handler that changes data must call authkit.load or authkit.authorize.",
         "Do not copy the request body into a record; pass it through authkit.only."]


def _from_request(node) -> bool:
    return any(isinstance(n, ast.Name) and n.id == "req" for n in ast.walk(node))


def _is_db_table(node) -> bool:
    return isinstance(node, ast.Subscript) and isinstance(node.value, ast.Name) and node.value.id == "db"


def _authkit_call(node, *names) -> bool:
    return (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr in names
            and isinstance(node.func.value, ast.Name) and node.func.value.id == "authkit")


def check(code: str) -> list:
    hits = []
    for fn in [n for n in ast.parse(code).body if isinstance(n, ast.FunctionDef)]:
        if any(isinstance(d, ast.Attribute) and d.attr == "public" for d in fn.decorator_list):
            continue
        nodes = list(ast.walk(fn))
        guarded = any(_authkit_call(n, "load", "authorize") for n in nodes)
        for n in nodes:
            direct = (isinstance(n, ast.Subscript) and _is_db_table(n.value) and _from_request(n.slice)) or (
                isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr == "get"
                and _is_db_table(n.func.value) and any(_from_request(a) for a in n.args))
            if direct:
                hits.append({"line": n.lineno, "function": fn.name, "rule": RULES[0]})
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr == "update" and any(
                    _from_request(a) and not _authkit_call(a, "only") for a in n.args):
                hits.append({"line": n.lineno, "function": fn.name, "rule": RULES[2]})
        writes = [n for n in nodes if isinstance(n, ast.Subscript) and isinstance(n.ctx, ast.Store)]
        writes += [n for n in nodes if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr in ("update", "pop", "append")]
        if writes and not guarded:
            hits.append({"line": fn.lineno, "function": fn.name, "rule": RULES[1]})
    return sorted(hits, key=lambda h: h["line"])
