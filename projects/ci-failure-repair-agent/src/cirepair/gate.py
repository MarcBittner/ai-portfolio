"""Fixed checks a proposed repair must pass. The model cannot edit the tests and never sees the hidden ones."""
from __future__ import annotations

import ast

from . import sandbox
from .jobs import Job
from .triage import summarize


def _signatures(code: str) -> dict[str, list[str]]:
    return {n.name: [a.arg for a in n.args.args] for n in ast.parse(code).body if isinstance(n, ast.FunctionDef)}


def judge(job: Job, patch: str) -> dict:
    checks: list[dict] = []

    def check(name: str, ok: bool, detail: str = "") -> bool:
        checks.append({"check": name, "ok": ok, "detail": "" if ok else detail})
        return ok

    def verdict() -> dict:
        return {"ok": all(c["ok"] for c in checks), "checks": checks}

    why = sandbox.unsafe_reason(patch)
    if not check("safe to run in the sandbox", why is None, why or ""):
        return verdict()
    if not check("same functions and arguments", _signatures(patch) == _signatures(job.head), "the function signature changed"):
        return verdict()
    own = sandbox.run(patch, job.tests)
    if not check("the failing tests now pass", sandbox.passed(own), summarize(own)):
        return verdict()
    hidden = sandbox.run(patch, job.hidden_tests)
    # the detail names no hidden input, so a retry cannot be tuned to it
    check("holds on tests the agent never saw", sandbox.passed(hidden), f"{sum(not r['ok'] for r in hidden)} hidden test(s) failed")
    return verdict()
