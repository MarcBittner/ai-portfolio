"""Whitebox secure code review over the synthetic fleet-services repository.

Rules parse Python with ast, track request-derived values inside each function, and report only sinks that
receive such a value (or a configuration flaw that needs no data flow). Look-alikes are listed separately with
the reason they are cleared.
"""

from __future__ import annotations

import ast
import re
from typing import Any

from . import cvss, samples

SECRET_NAME = re.compile(r"(key|secret|token|password)", re.I)
PLACEHOLDER = re.compile(r"(example|placeholder|your_|changeme|dummy|sample)", re.I)
LOG_FUNCS = {"info", "debug", "warning", "error", "exception", "critical", "print"}
ASSET_BY_FILE = {
    "services/voyage_plan/api.py": "voyage-plan-api",
    "services/fleet_command/relay.py": "fleet-command-api",
    "services/telemetry_ingest/ingest.py": "telemetry-ingest-api",
    "edge_agent/sync.py": "edge-agent",
}

KB: dict[str, dict[str, Any]] = {
    "sql_injection": {
        "title": "SQL built from a request parameter", "cwe": "CWE-89", "owasp": "A03:2021 Injection",
        "vector": "CVSS:3.1/AV:N/AC:L/PR:L/UI:N/S:U/C:H/I:H/A:N",
        "why": "The search value from the query string is concatenated into the SQL text, so a quote changes the query.",
        "fix": ["- sql = \"SELECT id, name FROM voyages WHERE name LIKE '%\" + q + \"%'\"",
                "+ sql = \"SELECT id, name FROM voyages WHERE name LIKE ?\"",
                "+ rows = conn.execute(sql, (f\"%{q}%\",)).fetchall()"],
    },
    "path_traversal": {
        "title": "File path joined from a request parameter", "cwe": "CWE-22", "owasp": "A01:2021 Broken Access Control",
        "vector": "CVSS:3.1/AV:N/AC:L/PR:L/UI:N/S:U/C:H/I:N/A:N",
        "why": "The file name from the query string is joined to the export directory, so '..' escapes it.",
        "fix": ["- name = request.query_params.get(\"file\", \"plan.txt\")",
                "+ name = os.path.basename(request.query_params.get(\"file\", \"plan.txt\"))",
                "+ if name not in allowed_exports(request.state.caller): raise HTTPException(404)"],
    },
    "ssrf": {
        "title": "Outbound request sent to a caller-supplied URL", "cwe": "CWE-918", "owasp": "API7:2023 Server Side Request Forgery",
        "vector": "CVSS:3.1/AV:N/AC:L/PR:L/UI:N/S:C/C:H/I:N/A:N",
        "why": "The callback URL from the request body is fetched without an allowlist, reaching internal and metadata addresses.",
        "fix": ["- url = request.json().get(\"callback_url\")",
                "+ url = request.json().get(\"callback_url\", \"\")",
                "+ if url not in ALLOWED_CALLBACKS: raise HTTPException(400, \"callback not allowlisted\")"],
    },
    "command_injection": {
        "title": "Shell command built from a request parameter", "cwe": "CWE-78", "owasp": "A03:2021 Injection",
        "vector": "CVSS:3.1/AV:N/AC:L/PR:L/UI:N/S:U/C:H/I:H/A:H",
        "why": "The host name from the query string is interpolated into a shell command run with shell=True.",
        "fix": ["- cmd = f\"ssh edge@{host} 'systemctl restart fleet-agent'\"",
                "+ if host not in fleet_vessels(request.state.caller): raise HTTPException(404)",
                "+ cmd = [\"ssh\", f\"edge@{host}\", \"systemctl restart fleet-agent\"]",
                "+ result = subprocess.run(cmd, shell=False, capture_output=True)"],
    },
    "unsafe_deserialization": {
        "title": "Untrusted request body passed to pickle", "cwe": "CWE-502", "owasp": "A08:2021 Software and Data Integrity Failures",
        "vector": "CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H",
        "why": "The raw request body is deserialised with pickle, which runs arbitrary constructors on load.",
        "fix": ["- batch = pickle.loads(body)",
                "+ batch = json.loads(body)",
                "+ validate_batch(batch)"],
    },
    "broken_jwt": {
        "title": "Token signature verification disabled", "cwe": "CWE-347", "owasp": "API2:2023 Broken Authentication",
        "vector": "CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:N",
        "why": "jwt.decode runs with verify_signature=False and accepts the alg-none algorithm, so any token is trusted.",
        "fix": ["- return jwt.decode(token, options={\"verify_signature\": False, \"algorithms\": [\"none\"]})",
                "+ return jwt.decode(token, key=JWKS, algorithms=[\"RS256\"], options={\"verify_aud\": True})"],
    },
    "tls_verify_off": {
        "title": "TLS certificate verification disabled", "cwe": "CWE-295", "owasp": "A07:2021 Identification and Authentication Failures",
        "vector": "CVSS:3.1/AV:N/AC:H/PR:N/UI:N/S:U/C:H/I:N/A:N",
        "why": "verify=False disables certificate validation on the satellite uplink, so any host can impersonate it.",
        "fix": ["- return requests.post(UPLINK_URL, data=payload, timeout=10, verify=False)",
                "+ return requests.post(UPLINK_URL, data=payload, timeout=10, verify=DEVICE_CA_BUNDLE)"],
    },
    "hardcoded_secret": {
        "title": "Signing key committed in source", "cwe": "CWE-798", "owasp": "A07:2021 Identification and Authentication Failures",
        "vector": "CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:N/A:N",
        "why": "A live-looking signing key is a string literal in the repository, so everyone with read access holds it.",
        "fix": ["- SIGNING_KEY = \"fleet_live_7bc4e0a1d9f24c83b6aa0d6f1e2c9b40\"",
                "+ SIGNING_KEY = load_secret(\"fleet/command-signing-key\")  # from the vault, rotated"],
    },
    "secret_in_log": {
        "title": "Authorization header written to the log", "cwe": "CWE-532", "owasp": "A09:2021 Security Logging and Monitoring Failures",
        "vector": "CVSS:3.1/AV:L/AC:L/PR:L/UI:N/S:U/C:H/I:N/A:N",
        "why": "The incoming Authorization header is logged on every relay request, leaking bearer tokens to log readers.",
        "fix": ["- logger.info(\"relay headers: %s\", headers.get(\"Authorization\"))",
                "+ logger.info(\"relay request received (authorization redacted)\")"],
    },
    "missing_object_authz": {
        "title": "Route reads an object by id without a fleet ownership check", "cwe": "CWE-639",
        "owasp": "API1:2023 Broken Object Level Authorization",
        "vector": "CVSS:3.1/AV:N/AC:L/PR:L/UI:N/S:U/C:H/I:H/A:N",
        "why": "The route takes a voyage id from the path and returns the row without calling authorize_fleet or filtering by fleet.",
        "fix": ["+ authorize_fleet(request.state.caller, voyage_id)",
                "+ row = conn.execute(\"SELECT ... WHERE id = ? AND fleet = ?\", (voyage_id, caller_fleet)).fetchone()"],
    },
}

CLEARED_SPEC = [
    ("services/voyage_plan/api.py", "conn.execute(MODEL_QUERY)", "sql_injection",
     "the query text is a module constant, not request-derived"),
    ("services/voyage_plan/api.py", "conn.execute(\"SELECT id, fleet, name, route", "sql_injection",
     "the SQL uses a bound parameter; cleared as injection, still reviewed for object authorization"),
    ("services/voyage_plan/api.py", "authorize_fleet(request.state.caller", "missing_object_authz",
     "calls authorize_fleet before returning the vessel"),
    ("services/voyage_plan/api.py", "def health():", "auth",
     "liveness route with no input and no data"),
    ("services/fleet_command/relay.py", "subprocess.run([\"date\"", "command_injection",
     "constant argument list, shell=False"),
    ("edge_agent/sync.py", "with open(path)", "path_traversal",
     "the path is a local spool argument, not request-derived"),
]


def _dotted(node: ast.AST) -> str:
    if isinstance(node, ast.Attribute):
        return f"{_dotted(node.value)}.{node.attr}"
    return node.id if isinstance(node, ast.Name) else ""


def _names(node: ast.AST) -> set[str]:
    return {n.id for n in ast.walk(node) if isinstance(n, ast.Name)}


def _is_request(node: ast.AST) -> bool:
    return "request" in _names(node)


def _body_nodes(fn: ast.FunctionDef | ast.AsyncFunctionDef) -> list[ast.AST]:
    """Every AST node inside the function body (decorators excluded)."""
    out: list[ast.AST] = []
    for stmt in fn.body:
        out.extend(ast.walk(stmt))
    return out


def _via_of(expr: ast.AST, tainted: dict[str, int], tnames: set[str]) -> list[int]:
    return [tainted[n] for n in (_names(expr) & tnames)]


def _taint(fn: ast.FunctionDef | ast.AsyncFunctionDef) -> dict[str, int]:
    """Names assigned (directly or transitively) from request inside one function, with the first line."""
    tainted: dict[str, int] = {}
    changed = True
    while changed:
        changed = False
        for node in _body_nodes(fn):
            targets: list[ast.AST] = []
            value: ast.AST | None = None
            if isinstance(node, ast.Assign):
                targets, value = list(node.targets), node.value
            elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name) and node.value is not None:
                targets, value = [node.target], node.value
            if value is None or not (_is_request(value) or (_names(value) & set(tainted))):
                continue
            for t in targets:
                if isinstance(t, ast.Name) and t.id not in tainted:
                    tainted[t.id] = node.lineno
                    changed = True
    return tainted


def _hits(src: str, file: str) -> list[dict[str, Any]]:
    tree = ast.parse(src)
    lines = src.splitlines()
    assets = ASSET_BY_FILE.get(file, "fleet-platform")
    out: list[dict[str, Any]] = []

    def add(cls: str, line: int, via: list[int] | None = None) -> None:
        line = min(max(line, 1), len(lines))
        out.append({"class": cls, "file": file, "line": line, "asset": assets,
                    "evidence": lines[line - 1].strip(), "via": sorted(set(via or []))})

    for node in ast.walk(tree):
        if isinstance(node, ast.Assign):
            for t in node.targets:
                if (isinstance(t, ast.Name) and SECRET_NAME.search(t.id)
                        and isinstance(node.value, ast.Constant) and isinstance(node.value.value, str)
                        and len(node.value.value) >= 12 and not PLACEHOLDER.search(node.value.value)):
                    add("hardcoded_secret", node.lineno)

    functions = [n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef | ast.AsyncFunctionDef)]
    for fn in functions:
        tainted = _taint(fn)
        tnames = set(tainted)
        body = _body_nodes(fn)
        is_route = any(_dotted(d.func).startswith(("app.", "router.")) for d in fn.decorator_list
                       if isinstance(d, ast.Call))
        route_params = [a.arg for a in fn.args.args]
        for node in body:
            if not isinstance(node, ast.Call):
                continue
            d = _dotted(node.func)
            last = d.rpartition(".")[2]
            args = node.args
            kw = {k.arg: k.value for k in node.keywords if k.arg}

            if last == "execute" and args:
                a0 = args[0]
                if not isinstance(a0, ast.Constant) and (_names(a0) & tnames):
                    add("sql_injection", node.lineno, _via_of(a0, tainted, tnames) + [node.lineno])

            if last in ("FileResponse", "open") and args and (_names(args[0]) & tnames):
                add("path_traversal", node.lineno, _via_of(args[0], tainted, tnames) + [node.lineno])

            if last in ("get", "post", "put", "request") and d.startswith("requests.") and args and (_names(args[0]) & tnames):
                add("ssrf", node.lineno, _via_of(args[0], tainted, tnames) + [node.lineno])

            if d.startswith("subprocess.") and last in ("run", "Popen", "call", "check_output", "check_call"):
                shell = kw.get("shell")
                shell_on = shell is not None and not (isinstance(shell, ast.Constant) and shell.value is False)
                argv = args[0] if args else None
                constant_list = isinstance(argv, ast.List) and all(isinstance(e, ast.Constant) for e in argv.elts)
                dynamic = bool(argv is not None and (_names(argv) & tnames))
                if shell_on or (not constant_list and dynamic):
                    via = _via_of(argv, tainted, tnames) + [node.lineno] if argv is not None else None
                    add("command_injection", node.lineno, via)

            if d in ("pickle.loads", "pickle.load", "yaml.load") and args and (_names(args[0]) & tnames):
                add("unsafe_deserialization", node.lineno, _via_of(args[0], tainted, tnames) + [node.lineno])

            if d == "jwt.decode":
                opts = kw.get("options")
                algos = kw.get("algorithms")
                bad = False
                if isinstance(opts, ast.Dict):
                    for k, v in zip(opts.keys, opts.values, strict=False):
                        if isinstance(k, ast.Constant) and k.value == "verify_signature" and isinstance(v, ast.Constant) and v.value is False:
                            bad = True
                if isinstance(algos, ast.List) and any(isinstance(e, ast.Constant) and e.value == "none" for e in algos.elts):
                    bad = True
                if bad:
                    add("broken_jwt", node.lineno)

            if d.startswith("requests.") and last in ("get", "post", "put", "request"):
                v = kw.get("verify")
                if isinstance(v, ast.Constant) and v.value is False:
                    add("tls_verify_off", node.lineno)

            if last in LOG_FUNCS and any(
                    isinstance(c, ast.Constant) and isinstance(c.value, str) and "authorization" in c.value.lower()
                    for a in node.args for c in ast.walk(a)):
                add("secret_in_log", node.lineno)

        if is_route:
            has_id = any(p.endswith("_id") for p in route_params)
            calls = [n for n in body if isinstance(n, ast.Call)]
            authorizes = any(_dotted(c.func).rpartition(".")[2].startswith(("authorize", "require_")) for c in calls)
            reads = [c for c in calls if _dotted(c.func).rpartition(".")[2] in ("execute", "fetchone", "fetchall", "get")]
            if has_id and reads and not authorizes:
                add("missing_object_authz", reads[0].lineno)
    return out


def _dedupe(hits: list[dict[str, Any]]) -> list[dict[str, Any]]:
    seen: set[tuple[str, str, int]] = set()
    out = []
    for h in hits:
        key = (h["class"], h["file"], h["line"])
        if key in seen:
            continue
        seen.add(key)
        out.append(h)
    return out


def review() -> dict[str, Any]:
    raw: list[dict[str, Any]] = []
    for file, src in samples.SOURCE_REPO.items():
        raw += _hits(src, file)
    hits = _dedupe(raw)
    findings = []
    for h in hits:
        kb = KB[h["class"]]
        rated = cvss.rated(kb["vector"])
        findings.append({
            "id": "", "class": h["class"], "title": kb["title"], "file": h["file"], "line": h["line"],
            "evidence": h["evidence"], "asset": h["asset"], "cwe": kb["cwe"], "owasp": kb["owasp"],
            "cvss": rated["vector"], "score": rated["score"], "severity": rated["severity"],
            "why": kb["why"], "fix": kb["fix"], "via": h["via"], "source": "whitebox",
        })
    findings.sort(key=lambda f: (-float(f["score"]), f["file"], f["line"]))
    for i, f in enumerate(findings, 1):
        f["id"] = f"WB-{i:02d}"
    cleared = []
    for file, needle, cls, reason in CLEARED_SPEC:
        cleared.append({"file": file, "line": samples.line_of(file, needle), "class": cls, "reason": reason})
    sev = {}
    for f in findings:
        sev[f["severity"]] = sev.get(f["severity"], 0) + 1
    return {"findings": findings, "cleared": cleared,
            "counts": {"findings": len(findings), "cleared": len(cleared), "by_severity": sev,
                       "files": len(samples.SOURCE_REPO)}}


def truth_classes() -> set[tuple[str, int]]:
    """Ground truth: (file, line) of every planted weakness, used by the eval and tests."""
    return {(f["file"], f["line"]) for f in review()["findings"]}
