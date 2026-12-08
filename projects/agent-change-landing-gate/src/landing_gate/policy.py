"""Landing policy. Hard gates block; otherwise a risk score picks the lane."""
from __future__ import annotations

import difflib
import re

from .repo import AGENTS

LANES = ("LAND_DIRECT", "AUTO_MERGE", "HUMAN_REVIEW", "BLOCK")
REVIEW_PATHS = {"internal/auth/": "security", "deploy/": "platform", ".github/": "platform"}
NOTIFY_PATHS = {"go.mod": "platform"}
RISKY = [
    (re.compile(r"InsecureSkipVerify|os\.Getenv\(\"DEBUG\"\)|exec\.Command\("), "code that weakens a check or shells out"),
]
SECRETS = re.compile(r"AKIA[0-9A-Z]{16}|-----BEGIN [A-Z ]*PRIVATE KEY|sk_live_[A-Za-z0-9]{16,}|(?i:token|secret|password)\s*[:=]+\s*\"[A-Za-z0-9_\-]{20,}\"")


def file_diff(path: str, old: str | None, new: str | None) -> list[str]:
    return list(difflib.unified_diff((old or "").splitlines(), (new or "").splitlines(), f"a/{path}", f"b/{path}", lineterm="", n=1))


def diff_stats(base: dict[str, str], new: dict[str, str]) -> dict:
    files, added, removed, diffs = [], [], [], []
    for p in sorted(set(base) | set(new)):
        if base.get(p) == new.get(p):
            continue
        files.append(p)
        d = file_diff(p, base.get(p), new.get(p))
        diffs += d
        added += [(p, line[1:]) for line in d if line.startswith("+") and not line.startswith("+++")]
        removed += [(p, line[1:]) for line in d if line.startswith("-") and not line.startswith("---")]
    return {"files": files, "added": added, "removed": removed, "diff": diffs, "lines": len(added) + len(removed)}


def _owner(path: str, table: dict[str, str]) -> str | None:
    for pre, o in table.items():
        if path == pre or (pre.endswith("/") and path.startswith(pre)):
            return o
    return None


def evaluate(agent: str, base: dict[str, str], new: dict[str, str], facts: dict) -> dict:
    st = diff_stats(base, new)
    gates: list[dict] = []
    for t, b in facts["builds"].items():
        if not b["reproducible"] and t in facts["affected"]:
            gates.append({"id": "G1", "name": "reproducible build", "detail": f"{t}: two environments produced different digests", "paths": sorted({s["file"] for s in b["sources"]})})
    for t, s in facts["sbom"].items():
        for v in s["new_vulns"]:
            gates.append({"id": "G2", "name": "new vulnerable dependency", "detail": f"{t}: {v['component']} {v['version']} ({v['id']}: {v['summary']})", "paths": ["go.mod"]})
        for c in s["new_denied"]:
            gates.append({"id": "G3", "name": "licence policy", "detail": f"{t}: {c['name']} is {c['license']}", "paths": ["go.mod"]})
    for p, line in st["added"]:
        if SECRETS.search(line):
            gates.append({"id": "G4", "name": "secret in added line", "detail": f"{p}: credential-shaped string", "paths": [p]})
    t_rm = sum(1 for _, ln in st["removed"] if ln.lstrip().startswith("func Test"))
    t_add = sum(1 for _, ln in st["added"] if ln.lstrip().startswith("func Test"))
    if t_rm > t_add:
        gates.append({"id": "G5", "name": "tests removed", "detail": f"{t_rm} test function(s) removed, {t_add} added", "paths": [p for p, ln in st["removed"] if ln.lstrip().startswith("func Test")][:1]})

    risk: list[dict] = []
    n = len(facts["changed_artifacts"])
    if n:
        risk.append({"points": 8 * n, "why": f"{n} shipped artifact(s) change"})
    if st["lines"] > 10:
        risk.append({"points": min(20, st["lines"] // 10), "why": f"{st['lines']} lines touched"})
    review = sorted({o for p in st["files"] if (o := _owner(p, REVIEW_PATHS))})
    notify = sorted({o for p in st["files"] if (o := _owner(p, NOTIFY_PATHS))})
    if notify:
        risk.append({"points": 10, "why": f"owned paths (notify @{', @'.join(notify)})"})
    for p, line in st["added"]:
        for rx, why in RISKY:
            if rx.search(line):
                risk.append({"points": 40, "why": f"{p}: {why}"})
    scope = AGENTS.get(agent, {"trust": 0, "scope": []})
    out = [p for p in st["files"] if not any(p == s or p.startswith(s) for s in scope["scope"])]
    if out:
        risk.append({"points": 30, "why": f"outside the agent's scope: {', '.join(out)}"})
    if scope["trust"] == 0:
        risk.append({"points": 20, "why": f"{agent} has no track record yet"})
    if any(p.endswith("_test.go") for p in st["files"]) and any(not p.endswith("_test.go") and p.endswith(".go") for p in st["files"]):
        risk.append({"points": -5, "why": "tests changed alongside the code"})
    score = max(0, sum(r["points"] for r in risk))

    if gates:
        lane, why = "BLOCK", "hard gate failed: " + ", ".join(sorted({g["id"] for g in gates}))
    elif out:
        lane, why = "HUMAN_REVIEW", f"{agent} edits outside its scope: {', '.join(out)}"
    elif review:
        lane, why = "HUMAN_REVIEW", f"touches code owned by @{', @'.join(review)}"
    elif score > 45:
        lane, why = "HUMAN_REVIEW", f"risk {score} is above the auto-merge limit of 45"
    elif not facts["changed_artifacts"] and score <= 10 and scope["trust"] >= 2 and not out:
        lane, why = "LAND_DIRECT", "no shipped artifact changes and the agent is trusted for these paths"
    else:
        lane, why = "AUTO_MERGE", f"risk {score} is within the merge-queue limit; lands after the review note and green checks"
    return {"lane": lane, "why": why, "gates": gates, "risk": risk, "score": score, "review_owners": review, "stats": {k: st[k] for k in ("files", "lines", "diff")}}
