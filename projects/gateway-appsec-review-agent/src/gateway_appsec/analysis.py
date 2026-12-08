"""Static analysis over source text. Detectors are deliberately broad (they flag anything that looks
risky); the matching checks further down re-derive the facts from the AST and are what the verifier uses."""
from __future__ import annotations

import ast
import re

SECRET_NAME = re.compile(r"key|secret|token|password", re.I)
DANGEROUS = {("pickle", "loads"), ("pickle", "load"), ("marshal", "loads"), ("yaml", "load"),
             ("builtins", "eval"), ("os", "system")}
LOG_ATTRS = {"append", "info", "debug", "warning", "error"}


def _line(src: str, n: int) -> str:
    lines = src.splitlines()
    return lines[n - 1].strip() if 0 < n <= len(lines) else ""


def _dotted(node: ast.AST) -> str:
    if isinstance(node, ast.Attribute):
        return f"{_dotted(node.value)}.{node.attr}"
    return node.id if isinstance(node, ast.Name) else ""


def _enclosing(tree: ast.AST) -> dict[int, ast.FunctionDef]:
    out: dict[int, ast.FunctionDef] = {}
    for fn in ast.walk(tree):
        if isinstance(fn, ast.FunctionDef | ast.AsyncFunctionDef):
            for n in ast.walk(fn):
                if hasattr(n, "lineno"):
                    out[n.lineno] = fn
    return out


def python_detectors(name: str, src: str) -> list[dict]:
    tree = ast.parse(src)
    hits: list[dict] = []

    def add(kind: str, node: ast.AST, detail: str) -> None:
        hits.append({"kind": kind, "file": name, "line": node.lineno, "snippet": _line(src, node.lineno),
                     "detail": detail})

    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            d = _dotted(node.func)
            if d in ("os.environ.get", "os.getenv") and len(node.args) == 2:
                key, default = node.args
                if (isinstance(key, ast.Constant) and SECRET_NAME.search(str(key.value))
                        and isinstance(default, ast.Constant) and isinstance(default.value, str) and default.value):
                    add("default-key", node, f"{key.value} falls back to a literal default")
            mod, _, fn = d.rpartition(".")
            if (mod, fn) in DANGEROUS:
                add("pickle", node, f"{d}() deserialises or executes its argument")
            if d.startswith("subprocess."):
                add("cmd-inj", node, f"{d}() starts a process")
            if fn == "execute" and node.args and not (isinstance(node.args[0], ast.Constant)):
                add("sql-dyn", node, "execute() receives a non-literal SQL string")
            if fn in LOG_ATTRS and any(re.search(r"authorization", ast.dump(a), re.I) for a in node.args):
                add("log-secret", node, "the Authorization header is written to a log")
        if isinstance(node, ast.Compare) and any(
                isinstance(c, ast.Constant) and c.value == "none" for c in node.comparators):
            add("jwt-none", node, "token algorithm compared with 'none'")
    return hits


def _names(node: ast.AST) -> set[str]:
    return {n.id for n in ast.walk(node) if isinstance(n, ast.Name)}


def _call_at(tree: ast.AST, line: int, name: str) -> ast.Call | None:
    """The call on `line` whose callee ends in `name` (a line can hold several chained calls)."""
    return next((n for n in ast.walk(tree) if isinstance(n, ast.Call) and n.lineno == line
                 and _dotted(n.func).rpartition(".")[2] == name), None)


def sql_is_tainted(src: str, line: int) -> bool:
    """True when the SQL string handed to execute() is built from a parameter of its function."""
    tree = ast.parse(src)
    call = _call_at(tree, line, "execute")
    fn = _enclosing(tree).get(line)
    if call is None or fn is None or not call.args:
        return False
    tainted = {a.arg for a in fn.args.args if a.arg != "self"}
    for stmt in ast.walk(fn):
        if isinstance(stmt, ast.Assign) and _names(stmt.value) & tainted:
            tainted |= {t.id for t in stmt.targets if isinstance(t, ast.Name)}
    expr = call.args[0]
    return bool(_names(expr) & tainted) and not isinstance(expr, ast.Constant)


def subprocess_is_dynamic(src: str, line: int) -> bool:
    call = next((c for c in ast.walk(ast.parse(src)) if isinstance(c, ast.Call) and c.lineno == line
                 and _dotted(c.func).startswith("subprocess.")), None)
    if call is None:
        return False
    if any(k.arg == "shell" and not (isinstance(k.value, ast.Constant) and k.value.value is False)
           for k in call.keywords):
        return True
    argv = call.args[0] if call.args else None
    return not (isinstance(argv, ast.List) and all(isinstance(e, ast.Constant) for e in argv.elts))


def route_table(routes_src: str) -> dict[str, dict]:
    """function name -> {route, public, admin, params, calls} for every @route(...) function."""
    out: dict[str, dict] = {}
    for fn in ast.walk(ast.parse(routes_src)):
        if not isinstance(fn, ast.FunctionDef):
            continue
        for dec in fn.decorator_list:
            if isinstance(dec, ast.Call) and _dotted(dec.func) == "route" and len(dec.args) >= 2:
                kw = {k.arg: getattr(k.value, "value", None) for k in dec.keywords}
                calls = {n.func.attr for n in ast.walk(fn) if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)}
                out[fn.name] = {"route": f"{dec.args[0].value} {dec.args[1].value}", "public": bool(kw.get("public")),
                                "admin": bool(kw.get("admin")), "params": [a.arg for a in fn.args.args],
                                "calls": calls, "names": _names(fn)}
    return out


def locate(table: dict[str, dict], src: str, hit: dict) -> str:
    """Map a static hit to the route that exposes it, else to its file."""
    fn = _enclosing(ast.parse(src)).get(hit["line"])
    if hit["kind"] == "log-secret":
        return next((t["route"] for t in table.values() if "LOG" in t["names"]), hit["file"])
    if fn is not None:
        for t in table.values():
            if fn.name in t["calls"]:
                return t["route"]
        if fn.name in table:
            return table[fn.name]["route"]
    return hit["file"]


def reaches_request_input(table: dict[str, dict], routes_src: str, helper: str) -> str | None:
    """The route whose handler passes a request-derived value (body/query) into helper()."""
    for fn in ast.walk(ast.parse(routes_src)):
        if isinstance(fn, ast.FunctionDef) and fn.name in table:
            for n in ast.walk(fn):
                if (isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr == helper
                        and _names(n) & {"body", "query"}):
                    return table[fn.name]["route"]
    return None


def workflow_findings(src: str) -> dict:
    lines = src.splitlines()
    prt = next((i + 1 for i, ln in enumerate(lines) if re.match(r"\s*pull_request_target\s*:", ln)), 0)
    head = next((i + 1 for i, ln in enumerate(lines)
                 if re.search(r"ref:\s*\$\{\{\s*github\.event\.pull_request\.head", ln)), 0)
    inject = next((i + 1 for i, ln in enumerate(lines)
                   if re.search(r"run:.*\$\{\{\s*github\.event\.(pull_request|issue|comment)\.(title|body)", ln)), 0)
    perms = next((i + 1 for i, ln in enumerate(lines) if re.match(r"\s*permissions:\s*write-all", ln)), 0)
    return {"pull_request_target": prt, "head_checkout": head, "script_injection": inject, "write_all": perms}


def dockerfile_findings(src: str) -> dict:
    lines = src.splitlines()
    last_from = max((i for i, ln in enumerate(lines) if ln.upper().startswith("FROM ")), default=0)
    user = [i + 1 for i, ln in enumerate(lines) if ln.upper().startswith("USER ") and i > last_from]
    pipe = next((i + 1 for i, ln in enumerate(lines) if re.search(r"curl[^|]*\|\s*(sh|bash)", ln)), 0)
    base = lines[last_from] if lines else ""
    return {"no_user": not user, "curl_pipe": pipe, "floating_base": "@sha256:" not in base, "from_line": last_from + 1}


def requirements_findings(src: str) -> dict:
    lines = [ln.strip() for ln in src.splitlines()]
    extra = next((i + 1 for i, ln in enumerate(lines) if ln.startswith("--extra-index-url")), 0)
    internal = [(i + 1, ln) for i, ln in enumerate(lines)
                if ln.startswith("acme-") and "==" not in ln and "--hash" not in ln]
    return {"extra_index": extra, "unpinned_internal": internal}
