import shlex

from .events import Case


def _line(text: str) -> str:
    return " ".join(text.split())


def command(case: Case, skip: list[str]) -> str:
    out = f"aws cloudformation continue-update-rollback --stack-name {shlex.quote(case.root.name)}"
    if skip:
        out += " \\\n  --resources-to-skip " + " \\\n    ".join(shlex.quote(s) for s in skip)
    return out


def script(case: Case, rows: list[dict], skip: list[str]) -> str:
    root = shlex.quote(case.root.name)
    out = ["#!/usr/bin/env bash", f"# Get {case.root.name} out of UPDATE_ROLLBACK_FAILED. Read it before you run it.",
           "set -euo pipefail"]
    if case.region:
        out.append(f"export AWS_REGION={case.region} AWS_DEFAULT_REGION={case.region}")
    out += ["", "# 1. Stop if somebody else already moved the stack.",
            (f"state=$(aws cloudformation describe-stacks --stack-name {root} "
            "--query 'Stacks[0].StackStatus' --output text)"),
            '[ "$state" = UPDATE_ROLLBACK_FAILED ] || { echo "The stack is in $state now"; exit 1; }']
    repairs = [r for r in rows if r["action"] in ("repair", "wait", "decide") and r["token"] not in skip]
    out += ["", "# 2. Repair first. A check that fails stops the script."]
    for r in repairs:
        out += [f"# {r['token']}: {_line(r['how'])}"]
        out += [r["check"]] if r["check"] else [f"read -rp {shlex.quote('Done for ' + r['token'] + '? Press Enter ')}"]
    if not repairs:
        out.append("# Nothing to repair.")
    out += ["", "# 3. Write down what the skipped resources run now."]
    named = [r for r in rows if r["token"] in skip]
    for r in named:
        out += [f"# {r['token']}: {_line(r['why'])}"] + ([r["check"]] if r["check"] and r["action"] == "skip" else [])
    if not named:
        out.append("# Nothing is skipped.")
    out += ["", "# 4. Continue on the parent stack. AWS refuses this call on a nested stack.", command(case, skip),
            f"aws cloudformation wait stack-rollback-complete --stack-name {root}",
            "", "# 5. Compare every stack with its template before the next deploy."]
    out += [f"aws cloudformation detect-stack-drift --stack-name {shlex.quote(s)} "
            "--query StackDriftDetectionId --output text" for s in case.stacks]
    return "\n".join(out) + "\n"
