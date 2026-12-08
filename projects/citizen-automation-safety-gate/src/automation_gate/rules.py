"""Static review of an automation script. Pure ast: the code under review is never executed here."""

import ast
import re

RANK = {"SHIP": 0, "ENGINEER_REVIEW": 1, "BLOCK": 2}
ALLOWED_IMPORTS = {"datetime", "json", "math", "re", "collections", "itertools", "statistics", "time"}
NETWORK = {"requests", "httpx", "urllib", "urllib3", "http", "smtplib", "ftplib", "aiohttp", "socket"}
UNSAFE_IMPORTS = {"os", "sys", "subprocess", "shutil", "ctypes", "importlib", "pickle", "builtins"}
UNSAFE_CALLS = {"eval", "exec", "compile", "__import__", "open", "getattr", "setattr", "globals", "vars"}
BULK = {"sms.send", "email.send_campaign"}
PAYMENTS = {"payments.charge", "payments.refund", "payments.payout", "payments.credit"}
EFFECTS = BULK | PAYMENTS | {"email.send_internal", "crm.update", "crm.create", "crm.delete", "crm.export_internal"}
PII = re.compile(r"(email|phone|ssn|social|dob|birth|address|income|credit_?card)", re.I)
SECRET_NAME = re.compile(r"(api_?key|token|secret|passw(or)?d|private_?key)", re.I)
GUARDS = {
    "optout": {"opted_out", "consent", "unsubscribed", "do_not_contact", "dnc"},
    "dedupe": {"seen", "dedupe", "dedup", "unique", "set"},
    "rate": {"rate_limit", "throttle", "sleep"},
    "quiet": {"is_quiet", "quiet_hours", "local_hour"},
}
BULK_RULES = {
    "optout": ("bulk_send_no_optout", "block",
               "Sends to a list without checking who has opted out. Texting opted-out people is a legal problem, not a style one."),
    "dedupe": ("bulk_send_no_dedupe", "review",
               "The same person can receive the message more than once: nothing removes repeated phone numbers."),
    "rate": ("bulk_send_no_rate_limit", "review",
             "Everything goes out at once. A bug cannot be stopped midway, and carriers throttle bursts."),
    "quiet": ("bulk_send_no_quiet_hours", "review",
              "Messages ignore the recipient's local time, so some arrive late at night."),
}


def call_name(node: ast.AST) -> str:
    if isinstance(node, ast.Attribute):
        base = call_name(node.value)
        return f"{base}.{node.attr}" if base else node.attr
    return node.id if isinstance(node, ast.Name) else ""


def tokens(node: ast.AST) -> set[str]:
    out: set[str] = set()
    for n in ast.walk(node):
        if isinstance(n, ast.Name):
            out.add(n.id.lower())
        elif isinstance(n, ast.Attribute):
            out.add(n.attr.lower())
        elif isinstance(n, ast.keyword) and n.arg:
            out.add(n.arg.lower())
        elif isinstance(n, ast.Constant) and isinstance(n.value, str) and len(n.value) < 40:
            out.add(n.value.lower())
    return out


def finding(rule, severity, line, message, evidence="", source="static"):
    return {"rule": rule, "severity": severity, "line": line, "message": message,
            "evidence": evidence, "source": source}


def redact(s: str) -> str:
    return s[:3] + "…" if len(s) > 3 else "…"


def _secrets(tree):
    for n in ast.walk(tree):
        pairs = []
        if isinstance(n, ast.Assign):
            pairs = [(call_name(t) or (t.slice.value if isinstance(t, ast.Subscript)
                                       and isinstance(t.slice, ast.Constant) else ""), n.value)
                     for t in n.targets]
        elif isinstance(n, ast.Dict):
            pairs = [(k.value, v) for k, v in zip(n.keys, n.values, strict=True)
                     if isinstance(k, ast.Constant) and isinstance(k.value, str)]
        elif isinstance(n, ast.keyword) and n.arg:
            pairs = [(n.arg, n.value)]
        for name, val in pairs:
            if not (isinstance(val, ast.Constant) and isinstance(val.value, str)):
                continue
            v = val.value
            if (SECRET_NAME.search(str(name)) and len(v) >= 12 and " " not in v) or (
                v.startswith("Bearer ") and len(v) > 14
            ):
                yield n.lineno if hasattr(n, "lineno") else val.lineno, v


def _imports(tree):
    for n in ast.walk(tree):
        mods = []
        if isinstance(n, ast.Import):
            mods = [a.name.split(".")[0] for a in n.names]
        elif isinstance(n, ast.ImportFrom) and n.module:
            mods = [n.module.split(".")[0]]
        for m in mods:
            yield n.lineno, m


def _functions(tree):
    return [n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)]


def _loops(fn):
    return [n for n in ast.walk(fn) if isinstance(n, ast.For | ast.While | ast.ListComp | ast.GeneratorExp)]


def check(code: str) -> dict:
    try:
        tree = ast.parse(code)
    except SyntaxError as e:
        f = [finding("syntax_error", "review", e.lineno or 1, f"The code does not parse: {e.msg}.")]
        return {"verdict": "ENGINEER_REVIEW", "findings": f}
    found = []
    mods = list(_imports(tree))
    pii_seen = sorted({t for t in tokens(tree) if PII.search(t) and len(t) < 20})
    for line, m in mods:
        if m in NETWORK:
            if pii_seen:
                found.append(finding(
                    "external_egress", "block", line,
                    "Calls a service outside the approved connectors while the script handles "
                    "personal data: " + ", ".join(pii_seen[:4]) + ".", m))
            else:
                found.append(finding("external_egress", "review", line,
                                     "Calls a service outside the approved connectors.", m))
        elif m in UNSAFE_IMPORTS:
            found.append(finding("unsafe_capability", "block", line,
                                 "Imports a module that can reach the machine itself.", m))
        elif m not in ALLOWED_IMPORTS:
            found.append(finding("unknown_import", "review", line,
                                 "Imports a library nobody has reviewed.", m))
    for n in ast.walk(tree):
        if isinstance(n, ast.Call) and call_name(n.func) in UNSAFE_CALLS:
            found.append(finding("unsafe_capability", "block", n.lineno,
                                 "Uses a call that can run or reach anything.", call_name(n.func)))
    for line, v in _secrets(tree):
        found.append(finding("hardcoded_secret", "block", line,
                             "A credential is written into the script, where anyone who sees "
                             "the script can use it.", redact(v)))
    for fn in _functions(tree):
        toks = tokens(fn)
        in_loop = {id(c) for lp in _loops(fn) for c in ast.walk(lp) if isinstance(c, ast.Call)}
        bulk = [c for c in ast.walk(fn) if isinstance(c, ast.Call)
                and call_name(c.func) in BULK and id(c) in in_loop]
        if bulk:
            first = min(c.lineno for c in bulk)
            for key, (rule, sev, msg) in BULK_RULES.items():
                if not toks & GUARDS[key]:
                    found.append(finding(rule, sev, first, msg, call_name(bulk[0].func)))
    for n in ast.walk(tree):
        if isinstance(n, ast.Call) and call_name(n.func) in PAYMENTS and not any(
            k.arg == "idempotency_key" for k in n.keywords
        ):
            found.append(finding(
                "payment_no_idempotency", "review", n.lineno,
                "A payment call without an idempotency key: if the request times out and the "
                "script retries, the money moves twice.", call_name(n.func)))
    fn_of = {}
    for fn in _functions(tree):
        for c in ast.walk(fn):
            fn_of.setdefault(id(c), fn)
    for n in ast.walk(tree):
        if isinstance(n, ast.Call) and call_name(n.func) in EFFECTS:
            fn = fn_of.get(id(n))
            if fn is None or "dry_run" not in {a.arg for a in fn.args.args + fn.args.kwonlyargs}:
                found.append(finding("no_dry_run", "review", n.lineno,
                                     "A side effect outside a function that accepts dry_run, so "
                                     "it cannot be rehearsed.", call_name(n.func)))
    found.sort(key=lambda f: (f["line"], f["rule"]))
    worst = max((2 if f["severity"] == "block" else 1 for f in found), default=0)
    return {"verdict": ["SHIP", "ENGINEER_REVIEW", "BLOCK"][worst], "findings": found}


def has_run_entrypoint(code: str) -> bool:
    try:
        tree = ast.parse(code)
    except SyntaxError:
        return False
    for n in tree.body:
        if isinstance(n, ast.FunctionDef) and n.name == "run":
            return [a.arg for a in n.args.args][:5] == ["crm", "sms", "email", "payments", "dry_run"]
    return False


def sdk_calls(code: str) -> set[str]:
    try:
        tree = ast.parse(code)
    except SyntaxError:
        return set()
    return {call_name(n.func) for n in ast.walk(tree)
            if isinstance(n, ast.Call) and call_name(n.func).split(".")[0] in
            {"crm", "sms", "email", "payments"}}
