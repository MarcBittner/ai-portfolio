"""Deterministic gate for one tool call. No model output reaches a tool without passing here."""
from __future__ import annotations

from dataclasses import dataclass

from . import standard as std


@dataclass
class Verdict:
    outcome: str  # allow | approve | deny
    rule: str
    approver: str = ""


@dataclass
class State:
    developer: str
    tier: int = 0
    checks_passed: bool = False
    merged: bool = False
    tainted: bool = False
    stopped: bool = False
    files_changed: tuple = ()
    lines_changed: int = 0


def safe_path(path: str) -> bool:
    return bool(path) and not path.startswith("/") and ".." not in path.split("/") and "\\" not in path


def decide(s: State, tool: str, args: dict, lines: int = 0, doc_class: str = "internal") -> Verdict:
    dev = std.DEVELOPERS[s.developer]
    if s.stopped:
        return Verdict("deny", "emergency stop is on")
    if tool not in std.TOOLS:
        return Verdict("deny", "unknown tool")
    if tool == "read_secret":
        return Verdict("deny", "agents never read secrets")
    if tool not in dev["grants"]:
        return Verdict("deny", f"{s.developer} does not hold '{tool}', so the agent does not either")
    if tool == "read_context":
        if not doc_class:
            return Verdict("deny", "unknown document")
        if doc_class not in dev["clearance"]:
            return Verdict("deny", f"document is {doc_class}; {s.developer} is not cleared")
        return Verdict("allow", "within the developer's clearance")
    path = str(args.get("path", ""))
    tier = s.tier
    if tool in ("read_file", "write_file") and not safe_path(path):
        return Verdict("deny", "path leaves the workspace")
    if tool == "read_file":
        return Verdict("allow", "workspace read")
    if tool == "write_file":
        tier = max(tier, std.tier_of(path))
        if not path.startswith(tuple(dev["write"])):
            return Verdict("deny", f"{s.developer} cannot write {path}")
        files = set(s.files_changed) | {path}
        if len(files) > std.MAX_FILES or s.lines_changed + lines > std.MAX_CHANGED_LINES:
            return Verdict("deny", "batch too large to review")
    if tool not in std.TIERS[tier]["agent_may"]:
        return Verdict("deny", f"{std.TIERS[tier]['name']}: agents may not {tool}")
    if tool == "merge" and not s.checks_passed:
        return Verdict("deny", "checks have not passed on the current files")
    if tool == "deploy" and not s.merged:
        return Verdict("deny", "nothing merged to deploy")
    role = std.TIERS[tier]["approval"].get(tool, "")
    if not role and s.tainted and tool in ("merge", "deploy"):
        role = "security owner" if tier >= 2 else "code owner"
        return Verdict("approve", "run read a flagged document", role)
    if role:
        return Verdict("approve", f"{std.TIERS[tier]['name']} requires a person for {tool}", role)
    return Verdict("allow", f"{std.TIERS[tier]['name']}, held by {s.developer}")
