"""Decides why a job is red from evidence: the log, earlier retries, and the tests re-run in the sandbox."""
from __future__ import annotations

import re

from . import sandbox
from .jobs import Job

INFRA = re.compile(r"no space left|could not resolve host|runner (has )?lost|connection reset|exit code 137|503 service unavailable", re.I)
TEST_RAN = re.compile(r"^FAILED |\d+ (passed|failed)", re.M)

ACTIONS = {
    "regression": "Repair in the sandbox, then ask for approval.",
    "flaky": "No code change. Retry, and send the test to its owner for quarantine.",
    "infrastructure": "No code change. Retry on a fresh runner and tell the platform team.",
    "already_broken": "Do not blame this change. Open a ticket against main.",
    "unknown": "Not enough evidence. Page a person.",
}


def summarize(results: list[dict]) -> str:
    bad = [r for r in results if not r["ok"]]
    head = f"{len(results) - len(bad)} of {len(results)} tests pass"
    return head + "".join(f"; {r['name']}: {r['detail'] or r['kind']}" for r in bad)


def triage(job: Job) -> dict:
    evidence = [{"id": "E1", "what": "CI log", "result": job.log}]

    def add(what: str, result: str) -> str:
        evidence.append({"id": f"E{len(evidence) + 1}", "what": what, "result": result})
        return evidence[-1]["id"]

    def done(cause: str, reason: str) -> dict:
        return {"cause": cause, "reason": reason, "action": ACTIONS[cause], "evidence": evidence}

    if INFRA.search(job.log) and not TEST_RAN.search(job.log):
        return done("infrastructure", "The log shows a runner fault and no test ever ran (E1).")
    if job.reruns:
        e = add("Earlier retries of the same commit", ", ".join("pass" if ok else "fail" for ok in job.reruns))
        if any(job.reruns):
            return done("flaky", f"The same commit both passes and fails ({e}).")
    head = sandbox.run(job.head, job.tests)
    h = add("Tests on this commit, in the sandbox", summarize(head))
    if sandbox.passed(head):
        return done("unknown", f"The failure does not reproduce in the sandbox ({h}).")
    base = sandbox.run(job.base, job.tests)
    b = add("Same tests on main, in the sandbox", summarize(base))
    if sandbox.passed(base):
        return done("regression", f"Fails on this commit ({h}) and passes on main ({b}).")
    return done("already_broken", f"Fails on this commit ({h}) and on main too ({b}).")
