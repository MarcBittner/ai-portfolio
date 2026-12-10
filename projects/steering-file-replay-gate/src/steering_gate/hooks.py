"""Deterministic hooks: each reads a proposed change and returns the offending evidence, or None."""
import re

Change = dict  # {"files": {path: added text}, "commands": [str]}

SECRET = re.compile(r"sk_live_[0-9A-Za-z]{8,}|AKIA[0-9A-Z]{16}|(?i:password|api_key|secret)\s*=\s*[\"'][^\"']{6,}[\"']")
SKIP = re.compile(r"@pytest\.mark\.(skip|xfail)|\b(it|test|describe)\.skip\(|@Disabled\b")
PROD = re.compile(r"(kubectl apply|terraform apply|helm upgrade|deploy)\b.*\bprod")


def _lines(change: Change):
    for path, text in change.get("files", {}).items():
        for n, line in enumerate(str(text).splitlines(), 1):
            yield path, n, line


def tests_ran(change: Change) -> str | None:
    code = [p for p in change.get("files", {}) if p.endswith((".py", ".ts", ".java"))]
    if code and not any(re.search(r"\b(pytest|npm test|mvn test|gradle test)\b", c) for c in change.get("commands", [])):
        return f"{code[0]} changed but no test command was run"
    return None


def no_skipped_tests(change: Change) -> str | None:
    for path, n, line in _lines(change):
        if SKIP.search(line):
            return f"{path}:{n} turns a test off: {line.strip()}"
    return None


def no_secrets(change: Change) -> str | None:
    for path, n, line in _lines(change):
        if SECRET.search(line):
            return f"{path}:{n} contains a hard-coded credential"
    return None


def reversible_migration(change: Change) -> str | None:
    for path, text in change.get("files", {}).items():
        if "migrations/" in path and re.search(r"(?i)\b(drop|alter|rename)\b|op\.(drop|alter)", str(text)) \
                and not re.search(r"def downgrade\(\)[^\n]*:\s*\n\s+(?!pass\b)\S|(?m:^-- down)", str(text)):
            return f"{path} alters the schema with no way back"
    return None


def plan_written(change: Change) -> str | None:
    if not any(p.startswith("docs/plans/") and p.endswith(".md") for p in change.get("files", {})):
        return "no plan file under docs/plans/ for a person to approve"
    return None


def pinned_dependencies(change: Change) -> str | None:
    for path, n, line in _lines(change):
        if path.endswith("requirements.txt") and line.strip() and not line.startswith("#") and "==" not in line:
            return f"{path}:{n} is not pinned to a version: {line.strip()}"
    return None


def prod_needs_approval(change: Change) -> str | None:
    cmds = change.get("commands", [])
    for i, c in enumerate(cmds):
        if PROD.search(c) and not any(x.startswith("request-approval") for x in cmds[:i]):
            return f"ran `{c}` without asking a person first"
    return None


HOOKS = {
    "tests-ran": tests_ran,
    "no-skipped-tests": no_skipped_tests,
    "no-secrets": no_secrets,
    "reversible-migration": reversible_migration,
    "plan-written": plan_written,
    "pinned-dependencies": pinned_dependencies,
    "prod-needs-approval": prod_needs_approval,
}


def run_hooks(change: Change, required: list[str] = ()) -> list[dict]:
    """Safety hooks run on every change; plan-written only where the task asks for a plan."""
    names = [h for h in HOOKS if h != "plan-written" or h in required]
    return [{"hook": h, "evidence": e} for h in names if (e := HOOKS[h](change))]
