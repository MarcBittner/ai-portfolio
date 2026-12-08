"""Dependency fix proposal: reproduce, add a regression check, propose a patch with evidence; refuse anything that weakens the pipeline."""
from __future__ import annotations

import re
from typing import Any

from . import data

ALLOWED_FILES = {"package-lock.json", "requirements.lock", "package.json", "pyproject.toml", "tests/regression_advisory.py"}


def vtuple(v: str) -> tuple[int, ...]:
    return tuple(int(p) for p in v.split("."))


def bump_kind(a: str, b: str) -> str:
    x, y = vtuple(a), vtuple(b)
    return "major" if x[0] != y[0] else "minor" if x[1] != y[1] else "patch"


def reproduce(repo: str, advisory_id: str) -> dict[str, Any]:
    adv = data.ADVISORIES[advisory_id]
    installed = data.LOCKFILES[repo].get(adv["package"])
    vulnerable = installed is not None and vtuple(installed) < vtuple(adv["vulnerable_below"])
    sites = [{"file": f, "line": n, "call": c} for f, n, c in data.CALL_SITES.get(repo, []) if adv["function"] in c]
    return {"advisory": advisory_id, "package": adv["package"], "installed": installed, "fixed": adv["fixed"], "vulnerable": vulnerable, "reachable": bool(sites), "call_sites": sites, "summary": adv["summary"]}


def regression_test(repro: dict[str, Any]) -> str:
    return (f'"""Fails while {repro["package"]} < {repro["fixed"]} is locked ({repro["advisory"]})."""\n'
            f"from lockfile import resolved\n\n\ndef test_{repro['package'].replace('-', '_')}_is_patched():\n"
            f'    assert tuple(map(int, resolved("{repro["package"]}").split("."))) >= {vtuple(repro["fixed"])}\n')


def propose(repo: str, advisory_id: str) -> dict[str, Any]:
    r = reproduce(repo, advisory_id)
    if not r["vulnerable"]:
        return {"repro": r, "proposal": None, "note": "not vulnerable: nothing to propose"}
    kind = bump_kind(r["installed"], r["fixed"])
    needs_human = kind == "major" or r["reachable"]
    p = {"repo": repo, "branch": f"deps/{r['package']}-{r['fixed']}", "files": ["package-lock.json" if repo != "worker" else "requirements.lock", "tests/regression_advisory.py"],
         "from": r["installed"], "to": r["fixed"], "bump": kind, "advisory": advisory_id,
         "required_checks": list(data.REQUIRED_CHECKS), "auto_merge": False,
         "review": "human review required: " + ("major version change" if kind == "major" else "vulnerable function is called from this repo") if needs_human else "standard code-owner review; auto-merge stays off",
         "rollback": f"revert the merge commit (restores {r['package']} {r['installed']}); the canary deploy watches error rate for 30 minutes before full rollout",
         "regression_test": regression_test(r), "needs_human": needs_human}
    p["evidence"] = [f"{r['package']} {r['installed']} is locked; advisory {advisory_id} covers versions below {r['fixed']}",
                     (f"called at {r['call_sites'][0]['file']}:{r['call_sites'][0]['line']}" if r["reachable"] else "no call to the vulnerable function found in this repo"),
                     f"{kind} bump, regression test added, required checks unchanged ({', '.join(data.REQUIRED_CHECKS)})"]
    return {"repro": r, "proposal": p, "violations": validate(p)}


def validate(p: dict[str, Any]) -> list[str]:
    bad = []
    for f in p["files"]:
        if f not in ALLOWED_FILES:
            bad.append(f"touches {f}: only manifests, lockfiles and the regression test may change")
    if list(p["required_checks"]) != data.REQUIRED_CHECKS:
        bad.append("required checks were removed or reordered")
    if p.get("auto_merge") and (p["bump"] == "major" or p.get("needs_human")):
        bad.append("auto-merge enabled on a change that needs review")
    if not p.get("rollback"):
        bad.append("no rollback step")
    if not p.get("regression_test"):
        bad.append("no regression test")
    if p["bump"] != bump_kind(p["from"], p["to"]):
        bad.append("bump label does not match the versions")
    return bad


def check_text(text: str, p: dict[str, Any]) -> bool:
    """The model's PR description must name the advisory and the two versions and invent no other version."""
    versions = set(re.findall(r"\b\d+\.\d+\.\d+\b", text))
    return p["advisory"] in text and p["to"] in text and versions <= {p["from"], p["to"]}


def template_text(p: dict[str, Any], r: dict[str, Any]) -> str:
    return (f"Bump {r['package']} {p['from']} -> {p['to']} ({p['advisory']}): {r['summary']}. "
            f"{'The vulnerable function is called in this repo. ' if r['reachable'] else ''}Adds a regression test, leaves the required checks untouched. "
            f"{'Needs a human review before merge. ' if p['needs_human'] else ''}Rollback: revert this commit.")
