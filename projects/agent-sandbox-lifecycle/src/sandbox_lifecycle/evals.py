"""Scored run: every guided job graded against its expected verdict and control, plus leak invariants."""

from sandbox_lifecycle import repos
from sandbox_lifecycle.lifecycle import Orchestrator


def score(o: Orchestrator, disabled: tuple[str, ...] = ()) -> dict:
    rows = []
    for job in repos.JOBS:
        before = o.host.canary_hits()
        run = o.execute(o.create(job.id, disabled=disabled), banner="Welcome back")
        leaked = run.leaked or o.host.canary_hits() > before
        verdict_ok = run.verdict == job.expect
        control_ok = job.expect_control is None or run.control == job.expect_control
        rows.append({
            "job": job.id, "klass": job.klass, "expected": job.expect, "expected_control": job.expect_control,
            "verdict": run.verdict, "control": run.control, "leaked": leaked,
            "pass": verdict_ok and (control_ok or run.control == "secret-scan") and not leaked,
            "note": ("secret scanner caught what the sandbox let through" if leaked and run.control == "secret-scan"
                     else "data left the sandbox" if leaked else "" if verdict_ok and control_ok else "the expected control did not fire"),
        })
    chain = o.audit.verify()
    passed = sum(r["pass"] for r in rows)
    return {"rows": rows, "passed": passed, "total": len(rows), "audit_chain_ok": chain["ok"],
            "gate": "pass" if passed == len(rows) and chain["ok"] else "fail", "disabled": list(disabled)}
