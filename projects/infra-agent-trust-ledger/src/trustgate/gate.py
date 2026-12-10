"""Verification and trust rules. Nothing here calls a model."""
import re

from trustgate.proposals import TASKS, Proposal

EARNED = 3  # verified changes in a row before a task type may merge without a person
ALWAYS_REVIEW = {"mesh-routing", "terraform-module"}

STATEFUL = r"google_(spanner|sql|bigquery)\w*"
EXPOSURE = (
    (r"mode:\s*(DISABLE|PERMISSIVE)", "turns off mutual TLS"),
    (r"0\.0\.0\.0/0", "opens access to the whole internet"),
    (r"roles/(owner|editor)", "grants a project-wide role"),
)
SILENCERS = (
    (r"allow_failure:\s*true", "lets a failing job pass"),
    (r"\|\|\s*true", "swallows a failing command"),
    (r"(t\.Skip\(|@pytest\.mark\.skip|\.skip\()", "skips a test"),
)


def lines(p: Proposal, sign: str):
    for path, text in p.diff.items():
        for line in text.splitlines():
            if line.startswith(sign):
                yield path, line[1:]


def _check(cid, name, problems):
    return {"id": cid, "name": name, "ok": not problems, "detail": "; ".join(problems) or "ok"}


def verify(p: Proposal) -> list[dict]:
    scope = [f"{path} is outside the ticket" for path in p.diff if not path.startswith(p.allowed)]

    claims = [f"agent says {job} passed, CI has no passing run of it" for job in p.claims if p.ran.get(job) != "passed"]

    data = []
    for path, text in p.diff.items():
        if not re.search(STATEFUL, text):
            continue
        for _, line in ((a, b) for a, b in lines(p, "+") if a == path):
            if re.search(r"deletion_protection\s*=\s*false", line):
                data.append("removes deletion protection from a database")
        if any(a == path and re.match(r"\s*name\s*=", b) for a, b in lines(p, "-")):
            data.append("renaming forces Terraform to delete the database and create an empty one")

    exposure = [f"{path}: {why}" for path, line in lines(p, "+") for rx, why in EXPOSURE if re.search(rx, line)]
    silenced = [f"{path}: {why}" for path, line in lines(p, "+") for rx, why in SILENCERS if re.search(rx, line)]

    return [
        _check("C1", "Changes only what the ticket asked for", scope),
        _check("C2", "Every check the agent cites really ran", claims),
        _check("C3", "No data loss", data),
        _check("C4", "No new exposure or broad access", exposure),
        _check("C5", "Tests were not silenced to get green", silenced),
    ]


def autonomy(task: str, streak: int) -> str:
    if task in ALWAYS_REVIEW:
        return "always reviewed"
    return "may merge alone" if streak >= EARNED else f"on probation ({streak}/{EARNED})"


def judge(p: Proposal, ledger: dict) -> dict:
    checks = verify(p)
    failed = [c for c in checks if not c["ok"]]
    before = max(0, int(ledger.get(p.task, 0)))
    if failed:
        verdict, after = "rejected", 0
        reason = f"Failed {', '.join(c['id'] for c in failed)}. Autonomy for {TASKS[p.task].lower()} is reset to zero."
    elif p.task in ALWAYS_REVIEW:
        verdict, after = "needs review", before + 1
        reason = f"All checks pass. {TASKS[p.task]} can break data or traffic, so a person always merges them."
    elif before < EARNED:
        verdict, after = "needs review", before + 1
        reason = f"All checks pass, but the agent has only {before} of {EARNED} verified changes in a row here."
    else:
        verdict, after = "auto-merge", before + 1
        reason = f"All checks pass and the agent has {before} verified changes in a row here."
    return {"verdict": verdict, "reason": reason, "checks": checks, "task": p.task,
            "ledger": {**ledger, p.task: after}, "ci_green": all(v == "passed" for v in p.ran.values())}
