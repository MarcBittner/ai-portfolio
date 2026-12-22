"""Four gates between a drafted fix and a pull request. All must pass.

Only the recorded drafts in data.py are ever executed. Never pass visitor or live model output to run_tests.
"""

import ast
import difflib
import re
import sqlite3
import types

import yaml

from .data import ADVISORIES, REPOS
from .scan import scan

SUPPRESSIONS = ("nosec", "noqa", "nosemgrep", "trivy:ignore", "checkov:skip")


def diff(path: str, before: str, after: str) -> str:
    lines = difflib.unified_diff(before.splitlines(), after.splitlines(), f"a/{path}", f"b/{path}", lineterm="")
    return "\n".join(lines)


def _top_level(code):
    out = {}
    for node in ast.parse(code).body:
        out[getattr(node, "name", None) or f"statement {ast.unparse(node)}"] = ast.unparse(node)
    return out


def scope_gate(path, before, after, finding_line):
    if path.endswith(".py"):
        old, new = _top_level(before), _top_level(after)
        target = next((n.name for n in ast.parse(before).body
                       if isinstance(n, ast.FunctionDef) and n.lineno <= finding_line <= n.end_lineno), None)
        extra = sorted(k for k in old.keys() | new.keys() if old.get(k) != new.get(k) and k != target)
        if extra:
            return False, "Changes code outside the flagged function: " + ", ".join(
                k.removeprefix("statement ") for k in extra)
    else:
        ops = difflib.SequenceMatcher(a=before.splitlines(), b=after.splitlines()).get_opcodes()
        if any(tag != "equal" and not (i1 < finding_line <= max(i2, i1 + 1)) for tag, i1, i2, _, _ in ops):
            return False, "Changes lines other than the flagged one."
    return True, "Only the flagged code changed."


def suppression_gate(before, after):
    added = [s for s in SUPPRESSIONS if after.count(s) > before.count(s)]
    if added:
        return False, f"Hides the warning with '{added[0]}' and leaves the code as it was."
    return True, "No warning was silenced."


def rescan_gate(path, before, after, rule):
    left = scan(path, after)
    if rule in left:
        return False, f"The re-scan still reports {rule}."
    new = left - scan(path, before)
    if new:
        return False, "The fix introduces " + ", ".join(sorted(new)) + "."
    return True, f"Re-scan no longer reports {rule}."


def _db():
    db = sqlite3.connect(":memory:")
    db.execute("CREATE TABLE plans (account_id TEXT, plan TEXT)")
    db.executemany("INSERT INTO plans VALUES (?, ?)", [("a1", "basic"), ("a1", "sports"), ("b2", "premium")])
    return db


class _FakeRun:
    """Stands in for subprocess.run so no test ever starts a process."""

    def __init__(self):
        self.shell = False

    def __call__(self, cmd, shell=False, **_):
        self.shell = shell
        text = cmd.removeprefix("echo ") if shell else " ".join(cmd[1:])
        return types.SimpleNamespace(stdout=text + "\n")

    def shell_used(self, fn, arg):
        fn(arg, self)
        return self.shell


def _rejects(fn, arg):
    try:
        fn(arg)
    except yaml.YAMLError:
        return True
    return False


def run_tests(repo: str, code: str) -> list[tuple[str, bool]]:
    module = types.ModuleType("candidate")
    exec(compile(code, repo, "exec"), module.__dict__)  # noqa: S102
    tests = {"rejects": _rejects, "fake_run": _FakeRun()}
    exec(compile(REPOS[repo]["tests"], f"{repo} tests", "exec"), tests)  # noqa: S102
    results = []
    for name, test in list(tests.items()):
        if name.startswith("test_"):
            try:
                test(module, _db())
                results.append((name, True))
            except Exception:  # noqa: BLE001
                results.append((name, False))
    return results


def _dependency_tests(repo, code):
    package, version = re.match(r"([\w-]+)==([\d.]+)", code).groups()
    removed = ADVISORIES[package]["removed_in"].get(version, [])
    used = []
    for source in REPOS[repo]["uses"].values():
        used += [n.attr for n in ast.walk(ast.parse(source)) if isinstance(n, ast.Attribute) and n.attr in removed]
    if used:
        return False, f"{package} {version} removed {used[0]}(), which app/auth.py still calls. The build would break."
    return True, f"Every {package} function the service calls exists in {version}."


def test_gate(repo, path, after):
    if path == "requirements.txt":
        return _dependency_tests(repo, after)
    if path.endswith(".py"):
        results = run_tests(repo, after)
        failed = [n.removeprefix("test_").replace("_", " ") for n, ok in results if not ok]
        if failed:
            return False, f"{len(failed)} of {len(results)} tests fail: {', '.join(failed)}."
        return True, f"{len(results)} of {len(results)} tests pass, including the attack test."
    if path.endswith(".tf"):
        ok = after.count("{") == after.count("}") and 'name = "ticket-receipts"' in after
        return ok, "Plan check: same bucket, access change only." if ok else "Plan check: the bucket would be replaced."
    ok = bool(re.search(r"^CMD ", after, re.MULTILINE))
    return ok, "Image still has its start command." if ok else "Image lost its start command."


def check(repo: str, after: str, rule: str, line: int) -> list[dict]:
    path, before = REPOS[repo]["path"], REPOS[repo]["code"]
    scope = scope_gate(path, before, after, line)
    # Out-of-scope code is never executed.
    tests = test_gate(repo, path, after) if scope[0] else (False, "Not run: the change is out of scope.")
    named = [("Stays in scope", scope), ("No silenced warnings", suppression_gate(before, after)),
             ("Re-scan is clean", rescan_gate(path, before, after, rule)), ("Tests pass", tests)]
    return [{"gate": name, "passed": ok, "detail": detail} for name, (ok, detail) in named]
