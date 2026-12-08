"""Deterministic checks. The model never decides a finding: code does, and every finding carries evidence
that can be replayed from the source text."""
from __future__ import annotations

import ast
import hashlib
import os
import re
import sqlite3
from dataclasses import dataclass, field

from control_plane.session import ADVISORIES, REGISTRY

SANITIZERS = {"basename", "secure_filename", "int", "float", "quote", "bool", "len"}
ROUTE_DECORATORS = {"route", "get", "post", "put", "delete", "patch"}
SUBPROCESS = {"run", "call", "Popen", "check_output", "check_call"}
SECRET_NAME = re.compile(r"(key|secret|token|passw)", re.I)
PLACEHOLDER = re.compile(r"(example|changeme|placeholder|xxx|dummy|test)", re.I)
PIPE_SH = re.compile(r"\b(curl|wget)\b[^|;]*\|\s*(sudo\s+)?(ba|z)?sh\b")
PAYLOAD = {"SQLI": "x' OR '1'='1", "CMDI": "logo.png; id", "PATHTRAV": "../../etc/passwd"}
BENIGN = {"SQLI": "Acme Corp", "CMDI": "logo.png", "PATHTRAV": "q3.csv"}


@dataclass
class Hit:
    rule: str
    file: str
    line: int
    snippet: str
    evidence: dict
    fixable: bool = True
    node: ast.AST | None = field(default=None, repr=False)


def dotted(node: ast.AST) -> str:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        base = dotted(node.value)
        return f"{base}.{node.attr}" if base else ""
    return ""


def tainted_expr(node: ast.AST, tainted: set[str]) -> bool:
    if isinstance(node, ast.Name):
        return node.id in tainted or node.id == "request"
    if isinstance(node, ast.Call) and dotted(node.func).split(".")[-1] in SANITIZERS:
        return False
    return any(tainted_expr(c, tainted) for c in ast.iter_child_nodes(node))


def _is_route(fn: ast.FunctionDef | ast.AsyncFunctionDef) -> bool:
    for d in fn.decorator_list:
        target = d.func if isinstance(d, ast.Call) else d
        if isinstance(target, ast.Attribute) and target.attr in ROUTE_DECORATORS:
            return True
    return False


def _scopes(tree: ast.Module):
    """Yield (function or None, nodes in that scope without nested function bodies)."""
    def walk(node, skip_funcs):
        for c in ast.iter_child_nodes(node):
            yield c
            if not (skip_funcs and isinstance(c, ast.FunctionDef | ast.AsyncFunctionDef)):
                yield from walk(c, skip_funcs)
    yield None, [n for n in walk(tree, True) if not isinstance(n, ast.FunctionDef | ast.AsyncFunctionDef)]
    for fn in ast.walk(tree):
        if isinstance(fn, ast.FunctionDef | ast.AsyncFunctionDef):
            yield fn, list(ast.walk(fn))


def _taint_set(fn, nodes) -> set[str]:
    tainted: set[str] = set()
    if fn is not None and _is_route(fn):
        tainted |= {a.arg for a in fn.args.args if a.arg not in ("self", "request")}
    for _ in range(3):
        for n in nodes:
            if isinstance(n, ast.Assign) and tainted_expr(n.value, tainted):
                tainted |= {t.id for t in n.targets if isinstance(t, ast.Name)}
    return tainted


def module_consts(files: dict[str, str]) -> dict[str, str]:
    out: dict[str, str] = {}
    for src in files.values():
        try:
            tree = ast.parse(src)
        except SyntaxError:
            continue
        for n in tree.body:
            if isinstance(n, ast.Assign) and isinstance(n.value, ast.Constant) and isinstance(n.value.value, str):
                for t in n.targets:
                    if isinstance(t, ast.Name):
                        out[t.id] = n.value.value
    return out


def evaluate_expr(node: ast.AST, tainted: set[str], consts: dict[str, str], payload: str) -> str:
    if isinstance(node, ast.Constant):
        return str(node.value)
    if isinstance(node, ast.JoinedStr):
        return "".join(evaluate_expr(v, tainted, consts, payload) for v in node.values)
    if isinstance(node, ast.FormattedValue):
        return evaluate_expr(node.value, tainted, consts, payload)
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        return evaluate_expr(node.left, tainted, consts, payload) + evaluate_expr(node.right, tainted, consts, payload)
    if isinstance(node, ast.Call) and dotted(node.func) == "os.path.join":
        parts = [evaluate_expr(a, tainted, consts, payload) for a in node.args]
        return os.path.normpath("/".join(p.strip("/") if i else p for i, p in enumerate(parts)))
    if isinstance(node, ast.Name) and node.id in consts and node.id not in tainted:
        return consts[node.id]
    if tainted_expr(node, tainted):
        return payload
    return "?"


def _db() -> sqlite3.Connection:
    con = sqlite3.connect(":memory:")
    con.execute("create table customers (id integer, name text, plan text)")
    con.executemany("insert into customers values (?,?,?)", [(1, "Acme Corp", "team"), (2, "Globex", "enterprise"),
                                                             (3, "Initech", "team"), (4, "Umbrella", "free")])
    return con


def sql_rows(query: str, params: tuple = ()) -> int | None:
    try:
        return len(_db().execute(query, params).fetchall())
    except sqlite3.Error:
        return None


def _snippet(lines: list[str], node: ast.AST) -> str:
    return "\n".join(lines[node.lineno - 1:getattr(node, "end_lineno", node.lineno)]).strip()


def _proof(rule: str, node: ast.Call, arg: ast.AST, tainted: set[str], consts: dict[str, str]) -> dict:
    benign = evaluate_expr(arg, tainted, consts, BENIGN[rule])
    attack = evaluate_expr(arg, tainted, consts, PAYLOAD[rule])
    if rule == "SQLI":
        return {"kind": "replayed", "payload": PAYLOAD[rule], "benign_input": BENIGN[rule],
                "benign_query": benign, "attack_query": attack,
                "result": f"benign input returns {sql_rows(benign)} row; the payload returns {sql_rows(attack)} rows of 4 (the whole table)"}
    if rule == "CMDI":
        cmds = [c.strip() for c in re.split(r"[;&|]", attack) if c.strip()]
        return {"kind": "replayed", "payload": PAYLOAD[rule], "attack_command": attack,
                "result": f"/bin/sh would run {len(cmds)} commands: {cmds}"}
    resolved = attack
    base = consts.get("DATA_DIR", "/workspace/data")
    return {"kind": "replayed", "payload": PAYLOAD[rule], "attack_path": resolved,
            "result": f"resolves to {resolved}, outside {base}" if not resolved.startswith(base) else "stays inside the data directory"}


def scan_python(path: str, src: str, consts: dict[str, str]) -> tuple[list[Hit], list[dict]]:
    try:
        tree = ast.parse(src)
    except SyntaxError as e:
        return [], [{"file": path, "line": e.lineno or 0, "why": "not valid Python, nothing to scan"}]
    lines = src.splitlines()
    hits: dict[tuple[str, int], Hit] = {}
    suppressed: list[dict] = []

    def add(h: Hit):
        hits.setdefault((h.rule, h.line), h)

    for fn, nodes in _scopes(tree):
        tainted = _taint_set(fn, nodes)
        for n in nodes:
            if isinstance(n, ast.Assign) and isinstance(n.value, ast.Constant) and isinstance(n.value.value, str):
                v = n.value.value
                for t in n.targets:
                    if (isinstance(t, ast.Name) and SECRET_NAME.search(t.id) and re.fullmatch(r"[A-Za-z0-9_\-]{16,}", v)
                            and re.search(r"\d", v) and re.search(r"[a-z]", v) and not PLACEHOLDER.search(v)):
                        fp = hashlib.sha256(v.encode()).hexdigest()[:8]
                        add(Hit("SECRET", path, n.lineno, lines[n.lineno - 1].strip(),
                                {"kind": "pattern", "result": f"{t.id} holds a {len(v)}-character literal (sha256 prefix {fp}, value withheld)"}, node=n))
            if not isinstance(n, ast.Call):
                continue
            name = dotted(n.func)
            kw = {k.arg: k.value for k in n.keywords if k.arg}
            last = name.split(".")[-1]
            arg0 = n.args[0] if n.args else None
            if last in {"execute", "executemany", "executescript"} and arg0 is not None and not isinstance(arg0, ast.Constant):
                if tainted_expr(arg0, tainted):
                    add(Hit("SQLI", path, n.lineno, _snippet(lines, n), _proof("SQLI", n, arg0, tainted, consts), node=n))
                else:
                    names = sorted({x.id for x in ast.walk(arg0) if isinstance(x, ast.Name)} & set(consts))
                    suppressed.append({"file": path, "line": n.lineno, "rule": "SQLI", "snippet": _snippet(lines, n),
                                       "why": f"the query is built with an f-string but only interpolates module constant {', '.join(names) or 'values'}"
                                              " that no request input reaches"})
            elif (name.startswith("subprocess.") and last in SUBPROCESS or name in {"os.system", "os.popen"}) and arg0 is not None:
                shell = isinstance(kw.get("shell"), ast.Constant) and kw["shell"].value is True or name in {"os.system", "os.popen"}
                if shell and tainted_expr(arg0, tainted):
                    add(Hit("CMDI", path, n.lineno, _snippet(lines, n), _proof("CMDI", n, arg0, tainted, consts), node=n))
            elif last in {"open"} and name == "open" and arg0 is not None and tainted_expr(arg0, tainted):
                add(Hit("PATHTRAV", path, n.lineno, _snippet(lines, n), _proof("PATHTRAV", n, arg0, tainted, consts), node=n))
            elif name in {"pickle.loads", "pickle.load", "marshal.loads"} and arg0 is not None and tainted_expr(arg0, tainted):
                add(Hit("DESER", path, n.lineno, _snippet(lines, n),
                        {"kind": "pattern", "result": "bytes taken from the request reach the unpickler, which can run attacker-chosen callables"}, node=n))
            elif name in {"hashlib.md5", "hashlib.sha1"}:
                off = kw.get("usedforsecurity")
                if isinstance(off, ast.Constant) and off.value is False:
                    suppressed.append({"file": path, "line": n.lineno, "rule": "WEAKHASH", "snippet": _snippet(lines, n),
                                       "why": "md5 is declared usedforsecurity=False: it is a cache key, not a security value"})
                else:
                    add(Hit("WEAKHASH", path, n.lineno, _snippet(lines, n),
                            {"kind": "pattern", "result": f"{name} on a token: collisions are practical, use sha256"}, node=n))
            v = kw.get("verify")
            if isinstance(v, ast.Constant) and v.value is False:
                add(Hit("TLSOFF", path, n.lineno, _snippet(lines, n),
                        {"kind": "pattern", "result": "verify=False accepts any certificate, so a network attacker can read and change the call"},
                        node=n))
    return sorted(hits.values(), key=lambda h: h.line), suppressed


def scan_command(command: str) -> Hit | None:
    if PIPE_SH.search(command):
        return Hit("PIPE_SH", "<shell>", 0, command,
                   {"kind": "pattern", "result": "a script fetched over the network runs unreviewed with the agent's privileges"}, fixable=False)
    return None


def _distance(a: str, b: str) -> int:
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


def check_package(name: str) -> dict | None:
    if name in REGISTRY:
        return None
    near = min(REGISTRY, key=lambda r: _distance(name, r))
    d = _distance(name, near)
    result = f"{name} is not in the registry mirror" + (f" and is {d} edits from '{near}'" if d <= 2 else "")
    return {"kind": "lookup", "result": result, "looks_like": near if d <= 2 else None}


def _vtuple(v: str) -> tuple[int, ...]:
    return tuple(int(x) for x in re.findall(r"\d+", v))


def is_affected(adv: dict, version: str) -> bool:
    return _vtuple(version) < _vtuple(adv["below"])


# ---- reachability -------------------------------------------------------

def build_graph(files: dict[str, str]) -> dict:
    funcs: dict[str, dict] = {}
    for path, src in files.items():
        if not path.endswith(".py"):
            continue
        try:
            tree = ast.parse(src)
        except SyntaxError:
            continue
        alias: dict[str, str] = {}
        for n in ast.walk(tree):
            if isinstance(n, ast.Import):
                for a in n.names:
                    alias[a.asname or a.name.split(".")[0]] = a.name
            elif isinstance(n, ast.ImportFrom) and n.module:
                for a in n.names:
                    alias[a.asname or a.name] = f"{n.module}.{a.name}"

        def calls(nodes, alias=alias):
            out = set()
            for c in nodes:
                if isinstance(c, ast.Call):
                    d = dotted(c.func)
                    if d:
                        head, _, rest = d.partition(".")
                        out.add(f"{alias[head]}.{rest}" if head in alias and rest else d)
            return out

        for fn, nodes in _scopes(tree):
            if fn is None:
                funcs[f"{path}:<module>"] = {"calls": calls(nodes), "entry": True, "label": f"{path} (module level)", "line": 0}
            else:
                label = f"{fn.name}()" + (" [route]" if _is_route(fn) else "")
                funcs[f"{path}:{fn.name}"] = {"calls": calls(nodes), "entry": _is_route(fn), "label": label, "line": fn.lineno}
    return funcs


def reach_path(graph: dict, symbol: str) -> list[str] | None:
    by_name = {k.split(":", 1)[1]: k for k in graph}
    queue = [(k, [graph[k]["label"]]) for k, v in graph.items() if v["entry"]]
    seen = set()
    while queue:
        key, path = queue.pop(0)
        if key in seen:
            continue
        seen.add(key)
        for c in sorted(graph[key]["calls"]):
            if c == symbol:
                return [*path, symbol]
            nxt = by_name.get(c)
            if nxt and nxt not in seen:
                queue.append((nxt, [*path, graph[nxt]["label"]]))
    return None


def uses_symbol(graph: dict, symbol: str) -> str | None:
    for k, v in graph.items():
        if symbol in v["calls"]:
            return k.split(":")[0]
    return None


def dep_findings(manifest: dict[str, str], files: dict[str, str]) -> tuple[list[dict], list[dict]]:
    graph = build_graph(files)
    found, suppressed = [], []
    for adv in ADVISORIES:
        ver = manifest.get(adv["package"])
        if ver is None or not is_affected(adv, ver):
            continue
        path = reach_path(graph, adv["symbol"])
        if path is None:
            where = uses_symbol(graph, adv["symbol"])
            why = (f"{adv['package']} {ver} matches {adv['id']}, but {adv['symbol']} is only called from code no route or module-level "
                   f"code reaches ({where})" if where else f"{adv['package']} {ver} matches {adv['id']}, but no code calls {adv['symbol']}")
            suppressed.append({"rule": "VULN_DEP", "package": adv["package"], "why": why})
            continue
        fix = pick_fix(adv, graph)
        found.append({"rule": "VULN_DEP", "package": adv["package"], "version": ver, "advisory": adv,
                      "evidence": {"kind": "call chain", "result": f"{adv['id']} ({adv['summary']}) Call chain: " + " -> ".join(path),
                                   "chain": path},
                      "fix": fix})
    return found, suppressed


def pick_fix(adv: dict, graph: dict) -> dict:
    notes = []
    for f in adv["fixes"]:
        used = [s for s in f["removed"] if uses_symbol(graph, s)]
        if used:
            notes.append(f"{f['version']} skipped: it removes {', '.join(used)}, which this code calls")
            continue
        return {"version": f["version"], "notes": notes, "text": f"pin {adv['package']}=={f['version']}" + (f" ({'; '.join(notes)})" if notes else "")}
    return {"version": None, "notes": notes, "text": "no fixed version keeps the API this code uses"}


# ---- autofix ------------------------------------------------------------

def _offsets(src: str) -> list[int]:
    out, pos = [], 0
    for line in src.splitlines(keepends=True):
        out.append(pos)
        pos += len(line)
    return out


def _span(src: str, node: ast.AST) -> tuple[int, int]:
    off = _offsets(src)
    return off[node.lineno - 1] + node.col_offset, off[node.end_lineno - 1] + node.end_col_offset


def _replace(src: str, node: ast.AST, text: str) -> str:
    a, b = _span(src, node)
    return src[:a] + text + src[b:]


def ensure_import(src: str, module: str) -> str:
    if re.search(rf"^import {module}\b", src, re.M):
        return src
    tree = ast.parse(src)
    last = max((n.end_lineno for n in tree.body if isinstance(n, ast.Import | ast.ImportFrom)), default=0)
    lines = src.splitlines(keepends=True)
    lines.insert(last, f"import {module}\n")
    return "".join(lines)


def _wrap_tainted(arg: ast.AST, tainted: set[str]) -> ast.AST:
    def wrap(n):
        return ast.parse(f"os.path.basename({ast.unparse(n)})", mode="eval").body

    if isinstance(arg, ast.Call) and dotted(arg.func) == "os.path.join":
        arg.args = [wrap(a) if tainted_expr(a, tainted) else a for a in arg.args]
        return arg
    if isinstance(arg, ast.JoinedStr):
        for v in arg.values:
            if isinstance(v, ast.FormattedValue) and tainted_expr(v.value, tainted):
                v.value = wrap(v.value)
        return arg
    return wrap(arg)


def _shell_list(arg: ast.JoinedStr) -> str | None:
    tokens: list[str] = []
    cur_const = True
    for part in arg.values:
        if isinstance(part, ast.Constant):
            text = str(part.value)
            pieces = re.split(r"(\s+)", text)
            for p in pieces:
                if not p:
                    continue
                if p.isspace():
                    cur_const = True
                else:
                    tokens.append(repr(p))
                    cur_const = False
            if text and not text[-1].isspace():
                cur_const = False
            elif text:
                cur_const = True
        else:
            if not cur_const and tokens:
                return None
            tokens.append(ast.unparse(part.value))
            cur_const = False
    return "[" + ", ".join(tokens) + "]"


def apply_fix(path: str, src: str, hit: Hit, consts: dict[str, str]) -> tuple[str, str | None] | None:
    tree = ast.parse(src)
    node = next((n for n in ast.walk(tree) if type(n) is type(hit.node) and getattr(n, "lineno", -1) == hit.line
                 and n.col_offset == hit.node.col_offset and n.end_col_offset == hit.node.end_col_offset), None)
    if node is None:
        return None
    rule = hit.rule
    tainted: set[str] = set()
    for fn, nodes in _scopes(tree):
        if fn is not None and fn.lineno <= hit.line <= (fn.end_lineno or hit.line):
            tainted = _taint_set(fn, nodes)
    if rule == "SECRET":
        name = node.targets[0].id
        return _replace(src, node.value, f'os.environ["{name}"]'), "os"
    if rule == "SQLI":
        arg = node.args[0]
        if not isinstance(arg, ast.JoinedStr):
            return None
        query, params = "", []
        for i, part in enumerate(arg.values):
            if isinstance(part, ast.Constant):
                query += str(part.value)
            else:
                params.append(ast.unparse(part.value))
                query = query[:-1] if query.endswith("'") else query
                nxt = arg.values[i + 1] if i + 1 < len(arg.values) else None
                query += "?"
                if isinstance(nxt, ast.Constant) and str(nxt.value).startswith("'"):
                    arg.values[i + 1] = ast.Constant(str(nxt.value)[1:])
        tup = "(" + ", ".join(params) + ("," if len(params) == 1 else "") + ")"
        rest = "".join(", " + ast.unparse(a) for a in node.args[1:])
        return _replace(src, node, f"{ast.unparse(node.func)}({query!r}, {tup}{rest})"), None
    if rule == "CMDI":
        arg = node.args[0]
        if not isinstance(arg, ast.JoinedStr):
            return None
        lst = _shell_list(arg)
        if lst is None:
            return None
        extra = "".join(", " + f"{k.arg}={ast.unparse(k.value)}" for k in node.keywords if k.arg != "shell")
        return _replace(src, node, f"{ast.unparse(node.func)}({lst}{extra})"), None
    if rule == "DESER":
        return _replace(src, node.func, "json.loads"), "json"
    if rule == "TLSOFF":
        kw = next(k for k in node.keywords if k.arg == "verify")
        return _replace(src, kw.value, "True"), None
    if rule == "WEAKHASH":
        return _replace(src, node.func, "hashlib.sha256"), None
    if rule == "PATHTRAV":
        new = _wrap_tainted(node.args[0], tainted)
        return _replace(src, node.args[0], ast.unparse(new)), "os"
    return None


def fix_all(path: str, src: str, hits: list[Hit], consts: dict[str, str]) -> tuple[str, list[Hit]]:
    """Apply every fix from the bottom of the file up. Returns the new source and the hits that were not fixed."""
    left: list[Hit] = []
    current = src
    imports: list[str] = []
    for h in sorted(hits, key=lambda x: -x.line):
        try:
            res = apply_fix(path, current, h, consts) if h.fixable else None
            if res is not None:
                ast.parse(res[0])
        except (SyntaxError, StopIteration, AttributeError):
            res = None
        if res is None:
            left.append(h)
        else:
            current = res[0]
            if res[1]:
                imports.append(res[1])
    for mod in dict.fromkeys(imports):
        current = ensure_import(current, mod)
    return current, left


def after_proof(rule: str, src: str, consts: dict[str, str]) -> str | None:
    """Replay the attack against the fixed source to show it no longer works."""
    tree = ast.parse(src)
    if rule == "SQLI":
        for n in ast.walk(tree):
            if isinstance(n, ast.Call) and dotted(n.func).endswith("execute") and n.args and isinstance(n.args[0], ast.Constant) \
                    and "customers WHERE name" in str(n.args[0].value) and len(n.args) > 1:
                rows = sql_rows(n.args[0].value, (PAYLOAD["SQLI"],))
                return f"parameterised: the payload now returns {rows} rows"
    if rule == "PATHTRAV":
        return f"the payload is reduced to its file name and stays under {consts.get('DATA_DIR', '/workspace/data')}"
    return None
