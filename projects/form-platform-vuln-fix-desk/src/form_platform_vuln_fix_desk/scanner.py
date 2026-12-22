"""Small AST scanner with the settings a security team tunes: rules, block threshold, suppressions."""

import ast
import re
from datetime import date, timedelta

SEVERITY = {"critical": 3, "high": 2, "medium": 1}
RULES = {
    "SQL001": ("critical", "SQL statement built from strings"),
    "TEN001": ("critical", "Submissions query without a tenant filter"),
    "NET001": ("high", "Outbound request to a URL that was never checked"),
    "SIG001": ("high", "Callback changes state without a constant-time signature check"),
    "SEC001": ("medium", "Name looks like a hard-coded secret"),
}
MAX_SUPPRESSION_DAYS = 90


def _calls(node):
    for n in ast.walk(node):
        if isinstance(n, ast.Call):
            f = n.func
            yield n, f.attr if isinstance(f, ast.Attribute) else getattr(f, "id", "")


def _text(node):
    return "".join(n.value for n in ast.walk(node) if isinstance(n, ast.Constant) and isinstance(n.value, str))


def _built(node):
    if isinstance(node, ast.JoinedStr):
        return any(isinstance(v, ast.FormattedValue) for v in node.values)
    if isinstance(node, ast.BinOp):
        return True
    return isinstance(node, ast.Call) and getattr(node.func, "attr", "") == "format"


def scan(source):
    found = []
    tree = ast.parse(source)
    for call, name in _calls(tree):
        if name == "execute" and call.args:
            sql = call.args[0]
            if _built(sql):
                found.append(("SQL001", call.lineno))
            text = " ".join(_text(sql).split()).lower()
            if "from submissions" in text and not re.search(r"\btenant_id\s*=", text):
                found.append(("TEN001", call.lineno))
    for fn in (n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)):
        names = {name for _, name in _calls(fn)}
        if "post" in names and "check_destination" not in names:
            found += [("NET001", c.lineno) for c, name in _calls(fn) if name == "post"]
        if fn.name.endswith("_callback") and "execute" in names and "compare_digest" not in names:
            found.append(("SIG001", fn.lineno))
    for n in ast.walk(tree):
        if (
            isinstance(n, ast.Assign)
            and isinstance(n.value, ast.Constant)
            and isinstance(n.value.value, str)
            and any(isinstance(t, ast.Name) and re.search(r"secret|token|key|password", t.id, re.I) for t in n.targets)
        ):
            found.append(("SEC001", n.lineno))
    return [{"rule": r, "severity": RULES[r][0], "message": RULES[r][1], "line": line} for r, line in sorted(set(found), key=lambda x: (x[1], x[0]))]


def validate(config, today=None):
    today = today or date.today()
    problems = []
    for i, s in enumerate(config.get("suppressions", []), 1):
        if s.get("rule") not in RULES:
            problems.append(f"suppression {i}: unknown rule")
        if len(str(s.get("reason", "")).strip()) < 15:
            problems.append(f"suppression {i}: give a reason of at least 15 characters")
        try:
            until = date.fromisoformat(str(s.get("expires", "")))
        except ValueError:
            problems.append(f"suppression {i}: expiry date required (YYYY-MM-DD)")
            continue
        if until > today + timedelta(days=MAX_SUPPRESSION_DAYS):
            problems.append(f"suppression {i}: expiry more than {MAX_SUPPRESSION_DAYS} days out")
        if until < today:
            problems.append(f"suppression {i}: expired on {until}, finding is reported again")
    return problems


def _suppressed(finding, module, config, today):
    for s in config.get("suppressions", []):
        if s.get("rule") != finding["rule"] or s.get("file") not in (module, "*"):
            continue
        try:
            until = date.fromisoformat(str(s.get("expires", "")))
        except ValueError:
            continue
        if today <= until <= today + timedelta(days=MAX_SUPPRESSION_DAYS) and len(str(s.get("reason", "")).strip()) >= 15:
            return True
    return False


def report(source, module, config, today=None):
    today = today or date.today()
    enabled = config.get("enabled", list(RULES))
    threshold = SEVERITY[config.get("block_at", "high")]
    out = []
    for f in scan(source):
        if f["rule"] not in enabled:
            continue
        hidden = _suppressed(f, module, config, today)
        out.append({**f, "file": f"{module}.py", "suppressed": hidden, "blocks": not hidden and SEVERITY[f["severity"]] >= threshold})
    return out
