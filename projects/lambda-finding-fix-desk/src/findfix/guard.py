"""One AST rule per defect class: the required check that keeps a fixed class from coming back. Parses, never runs."""
import ast

RULES = {
    "missing-owner-check": "a record looked up by a URL id with no reference to the caller's claims",
    "sql-string-building": "SQL built with an f-string, + or % and passed to execute()",
    "caller-chosen-object-key": "an object key taken from the request without the caller's store id",
    "unrestricted-fetch": "a URL from the request fetched with no host allow-list",
    "whole-event-logged": "the whole event written to a log",
    "unsafe-deserialization": "pickle.loads",
}


def _name(call: ast.Call) -> str:
    f = call.func
    return f.attr if isinstance(f, ast.Attribute) else getattr(f, "id", "")


def _built(node: ast.AST) -> bool:
    return isinstance(node, ast.JoinedStr | ast.BinOp) or (isinstance(node, ast.Call) and _name(node) == "format")


def check(source: str) -> list[dict]:
    tree = ast.parse(source)
    text = ast.unparse(tree)
    assigned = {t.id: n.value for n in ast.walk(tree) if isinstance(n, ast.Assign) for t in n.targets if isinstance(t, ast.Name)}
    has_claims = "'claims'" in text
    found = {}

    def hit(rule, node):
        found.setdefault((rule, node.lineno), {"rule": rule, "line": node.lineno, "why": RULES[rule]})

    for n in ast.walk(tree):
        if not isinstance(n, ast.Call):
            continue
        name, args = _name(n), n.args
        if name == "execute" and args:
            q = assigned.get(args[0].id, args[0]) if isinstance(args[0], ast.Name) else args[0]
            if _built(q):
                hit("sql-string-building", n)
        if name == "get_receipt" and "'pathParameters'" in text and not has_claims:
            hit("missing-owner-check", n)
        if name == "get_object" and "'queryStringParameters'" in text and not has_claims:
            hit("caller-chosen-object-key", n)
        if name == "fetch" and "'body'" in text and "ALLOWED_HOSTS" not in text:
            hit("unrestricted-fetch", n)
        if name in ("log", "print", "info", "debug", "warning", "error"):
            nodes = [x for a in args for x in ast.walk(a)]
            narrowed = {id(x.value) for x in nodes if isinstance(x, ast.Subscript | ast.Attribute)}
            if any(isinstance(x, ast.Name) and x.id == "event" and id(x) not in narrowed for x in nodes):
                hit("whole-event-logged", n)
        if name == "loads" and isinstance(n.func, ast.Attribute) and getattr(n.func.value, "id", "") == "pickle":
            hit("unsafe-deserialization", n)
    return sorted(found.values(), key=lambda f: (f["line"], f["rule"]))
