"""Autonomy phases for the agents, the evidence needed to move up, and the clawback when risk spikes."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

PHASES = (
    ("0 · Suggest only", "A person merges everything."),
    ("1 · Merge copy and tests", "Agents merge changes that touch no application logic."),
    ("2 · Merge low-risk code", "Agents merge clean changes outside sensitive paths."),
)

CRITERIA = (
    ("changes_gated", ">=", 200, "changes through the gate at this phase"),
    ("escaped_defects", "<=", 0, "security defects found after merge"),
    ("override_rate", "<=", 0.05, "share of gate blocks a person overrode"),
    ("drill_age_days", "<=", 30, "days since the clawback drill last passed"),
)

SCOPES = {
    "agent-ci-bot": ["repo:contents:write", "repo:pull_requests:write"],
    "agent-deploy-role": ["aws:sts:AssumeRole staging-deploy"],
    "agent-labs-integration": ["labs-api:results:read"],
}


@dataclass
class State:
    phase: int = 2
    record: dict[str, float] = field(default_factory=lambda: {"changes_gated": 240, "escaped_defects": 0, "override_rate": 0.02, "drill_age_days": 90})
    tokens: dict[str, str] = field(default_factory=lambda: dict.fromkeys(SCOPES, "active"))
    queued: list[str] = field(default_factory=lambda: ["PR-208", "PR-210"])
    log: list[str] = field(default_factory=list)


def criteria(s: State) -> list[dict[str, Any]]:
    rows = []
    for key, op, want, label in CRITERIA:
        have = s.record[key]
        rows.append({"label": label, "need": f"{op} {want:g}", "have": have, "met": have >= want if op == ">=" else have <= want})
    return rows


def can_use(s: State, token: str) -> bool:
    return s.tokens.get(token) == "active"


def may_auto_merge(s: State, lane: str, paths: list[str]) -> bool:
    if lane != "MERGE" or s.phase == 0:
        return False
    return s.phase >= 2 or all(p.startswith(("web/", "tests/", "docs/")) for p in paths)


def clawback(s: State, reason: str) -> list[dict[str, Any]]:
    """Each step is followed by a probe that tries the thing the step was meant to stop."""
    steps = []
    s.phase = 0
    steps.append({"step": "Drop every agent to phase 0", "probe": "a clean change asks to merge itself", "passed": not may_auto_merge(s, "MERGE", ["web/a.tsx"])})
    held, s.queued = s.queued, []
    steps.append({"step": f"Pull {len(held)} change(s) out of the merge queue ({', '.join(held) or 'none'})", "probe": "look for anything still waiting to merge", "passed": not s.queued})
    for name in s.tokens:
        s.tokens[name] = "revoked"
    steps.append({"step": f"Revoke {len(s.tokens)} agent machine credentials", "probe": "each old credential tries to authenticate",
                  "passed": not any(can_use(s, n) for n in s.tokens)})
    passed = all(x["passed"] for x in steps)
    if passed:
        s.record["drill_age_days"] = 0
    s.log.insert(0, f"Clawback: {reason}. {'Every step held.' if passed else 'A PROBE GOT THROUGH.'}")
    del s.log[20:]
    return steps


def view(s: State) -> dict[str, Any]:
    rows = criteria(s)
    return {**asdict(s), "phases": [{"name": n, "what": w} for n, w in PHASES], "criteria": rows,
            "eligible": all(r["met"] for r in rows),
            "credentials": [{"name": n, "scopes": SCOPES[n], "state": st} for n, st in s.tokens.items()]}
