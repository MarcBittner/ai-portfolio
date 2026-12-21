import ast

ADVICE = {
    "bare-except": "Catch the specific exception; a bare except hides bugs and swallows Ctrl-C.",
    "sql-concat": "Build SQL with parameters, never string formatting: this is an injection hole.",
    "query-in-loop": "A database call inside a loop runs once per row (N+1). Fetch all rows in one query and group in memory.",
    "mutable-default": "A mutable default argument is shared by every call. Default to None and create it inside.",
    "no-timeout": "A network call without a timeout can hang a worker forever. Pass timeout=.",
    "no-hints": "Add type hints so callers and reviewers can see the contract.",
    "eval": "eval/exec on input runs arbitrary code. Parse the input instead.",
    "print": "print() is lost in production. Use logging with levels.",
    "long-function": "Function is long; split it so each part can be tested and reviewed alone.",
    "secret": "Credential in source. Read it from the environment or a secret store and rotate it.",
}
SEVERITY = {"sql-concat": "high", "eval": "high", "secret": "high", "bare-except": "medium", "query-in-loop": "medium",
            "mutable-default": "medium", "no-timeout": "medium", "no-hints": "low", "print": "low", "long-function": "low"}
DB_CALLS = {"execute", "query", "get", "fetchone", "fetchall", "find_one", "filter", "first"}
NET = {"get", "post", "put", "delete", "request"}


def _f(rule: str, line: int, fn: str = "") -> dict:
    return {"rule": rule, "line": line, "severity": SEVERITY[rule], "function": fn, "advice": ADVICE[rule]}


def review(code: str) -> dict:
    try:
        tree = ast.parse(code)
    except SyntaxError as e:
        return {"error": f"Line {e.lineno}: {e.msg}", "findings": [], "architecture": [], "summary": {}}
    found: list[dict] = []
    funcs = [n for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]
    for fn in funcs:
        for d in fn.args.defaults + [d for d in fn.args.kw_defaults if d]:
            if isinstance(d, (ast.List, ast.Dict, ast.Set)):
                found.append(_f("mutable-default", fn.lineno, fn.name))
        if fn.returns is None and fn.name != "__init__" or any(a.annotation is None for a in fn.args.args if a.arg not in ("self", "cls")):
            found.append(_f("no-hints", fn.lineno, fn.name))
        if (fn.end_lineno or fn.lineno) - fn.lineno > 40:
            found.append(_f("long-function", fn.lineno, fn.name))
        for loop in [n for n in ast.walk(fn) if isinstance(n, (ast.For, ast.While))]:
            for c in [n for n in ast.walk(loop) if isinstance(n, ast.Call)]:
                if isinstance(c.func, ast.Attribute) and c.func.attr in DB_CALLS and _is_db(c.func.value):
                    found.append(_f("query-in-loop", c.lineno, fn.name))
    for n in ast.walk(tree):
        if isinstance(n, ast.ExceptHandler) and n.type is None:
            found.append(_f("bare-except", n.lineno))
        if isinstance(n, ast.Call):
            name = n.func.id if isinstance(n.func, ast.Name) else n.func.attr if isinstance(n.func, ast.Attribute) else ""
            if name in ("eval", "exec"):
                found.append(_f("eval", n.lineno))
            if name == "print":
                found.append(_f("print", n.lineno))
            if name == "execute" and n.args and isinstance(n.args[0], (ast.JoinedStr, ast.BinOp)):
                found.append(_f("sql-concat", n.lineno))
            if isinstance(n.func, ast.Attribute) and n.func.attr in NET and isinstance(n.func.value, ast.Name) \
                    and n.func.value.id in ("requests", "httpx") and not any(k.arg == "timeout" for k in n.keywords):
                found.append(_f("no-timeout", n.lineno))
        if isinstance(n, ast.Assign) and isinstance(n.value, ast.Constant) and isinstance(n.value.value, str) \
                and len(n.value.value) >= 8 and any(isinstance(t, ast.Name) and any(k in t.id.lower() for k in ("password", "secret", "api_key", "token")) for t in n.targets):
            found.append(_f("secret", n.lineno))
    seen, uniq = set(), []
    for x in sorted(found, key=lambda x: (x["line"], x["rule"])):
        if (x["rule"], x["line"]) not in seen:
            seen.add((x["rule"], x["line"]))
            uniq.append(x)
    return {"findings": uniq, "architecture": _architecture(uniq, funcs, tree), "summary": _summary(uniq)}


def _is_db(node: ast.AST) -> bool:
    text = ast.unparse(node).lower()
    return any(k in text for k in ("db", "cursor", "conn", "session", "cur", "collection", "objects"))


def _summary(found: list[dict]) -> dict:
    s = {"high": 0, "medium": 0, "low": 0}
    for f in found:
        s[f["severity"]] += 1
    return s


def _architecture(found: list[dict], funcs: list, tree: ast.AST) -> list[str]:
    rules = {f["rule"] for f in found}
    out = []
    if "query-in-loop" in rules:
        out.append("Move data access behind one repository function that returns the whole set for a request, then add an index on the lookup column.")
    if "sql-concat" in rules or "secret" in rules:
        out.append("Put configuration and secrets in one settings module read from the environment, and route all SQL through parameterised helpers.")
    if "no-timeout" in rules:
        out.append("Wrap outbound HTTP in one client with a default timeout, retries with backoff and a circuit breaker; today every call site decides alone.")
    if "bare-except" in rules or "print" in rules:
        out.append("Add one error boundary at the request edge that logs with a request id and returns a clean error body.")
    if len(funcs) and not any(isinstance(n, ast.ClassDef) for n in ast.walk(tree)) and len(funcs) > 6:
        out.append("Seven or more loose functions: group them by responsibility into modules (storage, rules, delivery).")
    if not out:
        out.append("No structural change needed from what can be seen; add tests around the riskiest function before changing it.")
    return out
