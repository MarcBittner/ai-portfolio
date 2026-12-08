"""Proposal, simulated plan, blast radius, approval and audit. Deterministic; the model only phrases."""

from __future__ import annotations

import difflib
import hashlib
import time
from collections import OrderedDict
from dataclasses import dataclass, field
from typing import Any

from .checks import BY_ID, ENV, MAIN, WEIGHT, Files, assess, unpinned
from .files import WORKSPACES
from .hcl import attr, blocks

LIMIT = 12
FORCE_NEW = {
    "aws_ecr_repository": {"name"},
    "aws_s3_bucket": {"bucket"},
    "aws_cloudwatch_log_group": {"name"},
    "aws_iam_role": {"name"},
}


class Conflict(Exception):
    pass


class Forbidden(Exception):
    pass


def diff(before: Files, after: Files) -> str:
    out = []
    for p in sorted(set(before) | set(after)):
        a, b = before.get(p, ""), after.get(p, "")
        if a != b:
            out += difflib.unified_diff(a.splitlines(), b.splitlines(), f"a/{p}", f"b/{p}", lineterm="", n=2)
    return "\n".join(out)


def _resources(f: Files) -> dict[str, str]:
    return {b.key: b.body for b in blocks(f.get(MAIN, ""), "resource")}


def _replaced(rtype: str, old: str, new: str) -> bool:
    return any(attr(old, k) != attr(new, k) for k in FORCE_NEW.get(rtype, ()))


def _consumers(f: Files) -> list[str]:
    return [w for w in WORKSPACES if blocks(f.get(ENV.format(w), ""), "module")]


def blast(before: Files, after: Files) -> dict[str, Any]:
    """Resource instances the change can touch: module edits reach every consuming workspace; a
    source or version change re-plans every resource of the module in that workspace; a replacement counts triple."""
    ra, rb = _resources(before), _resources(after)
    add = [k for k in rb if k not in ra]
    gone = [k for k in ra if k not in rb]
    changed = [k for k in rb if k in ra and ra[k] != rb[k]]
    replaced = [k for k in changed if _replaced(k.split(".")[0], ra[k], rb[k])]
    ws = len(_consumers(after))
    per_ws = len(add) + len(gone) + len(changed) + 2 * len(replaced)
    inst = per_ws * ws
    plan = {"add": len(add) * ws, "change": (len(changed) - len(replaced)) * ws, "destroy": len(gone) * ws,
            "replace": len(replaced) * ws}
    detail = []
    if per_ws:
        detail.append(f"module edit: {len(add)} added, {len(changed)} changed, {len(gone)} removed in each of {ws} workspaces")
    moved = [w for w in WORKSPACES if before.get(ENV.format(w)) != after.get(ENV.format(w))]
    if moved:
        n = len(rb)
        inst += n * len(moved)
        plan["change"] += n * len(moved)
        detail.append(f"module source or version changed in {', '.join(moved)}: all {n} resources are re-planned in each")
    return {"instances": inst, "limit": LIMIT, "blocked": inst > LIMIT, "detail": detail, "plan": plan,
            "plan_line": f"Plan: {plan['add']} to add, {plan['change']} to change, {plan['destroy']} to destroy"
                         + (f", {plan['replace']} to replace" if plan["replace"] else "") + "."}


def make_proposal(files: Files, check: str, scope: list[str] | None = None) -> dict[str, Any]:
    c = BY_ID[check]
    if scope is not None and not (c.scoped and set(scope) <= set(WORKSPACES) and scope):
        raise ValueError("scope is only valid for workspace-level changes")
    after = c.fix(files, scope or [])
    changed = {p: t for p, t in after.items() if files.get(p) != t}
    b = blast(files, after)
    slice_ = None
    if b["blocked"] and c.scoped and scope is None:
        todo = [w for w in WORKSPACES if w in unpinned(files)]
        for i in range(1, len(todo) + 1):
            if blast(files, c.fix(files, todo[:i]))["instances"] <= LIMIT:
                slice_ = todo[:i]
            else:
                break
    d = diff(files, after)
    return {"check": check, "title": c.title, "severity": c.severity, "scope": scope or None, "diff": d,
            "files": changed, "blast": b, "slice": slice_, "diff_sha256": hashlib.sha256(d.encode()).hexdigest(),
            "score_after": assess(after)["score"]}


def rank(files: Files) -> list[dict[str, Any]]:
    out = []
    for f in assess(files)["findings"]:
        p = make_proposal(files, f["check"])
        out.append({**f, "weight": WEIGHT[f["severity"]], "blast": p["blast"]["instances"],
                    "blocked": p["blast"]["blocked"], "slice": p["slice"]})
    return sorted(out, key=lambda x: (-x["weight"], x["blast"], x["check"]))


@dataclass
class RepoState:
    files: Files
    proposals: dict[str, dict[str, Any]] = field(default_factory=dict)
    audit: list[dict[str, Any]] = field(default_factory=list)
    seq: int = 0


class Store:
    def __init__(self, cap: int = 300):
        self.cap, self.items = cap, OrderedDict()

    def get(self, session: str, repo: str, loader) -> RepoState:
        key = (session, repo)
        if key not in self.items:
            self.items[key] = RepoState(loader(repo))
            while len(self.items) > self.cap:
                self.items.popitem(last=False)
        self.items.move_to_end(key)
        return self.items[key]

    def reset(self, session: str, repo: str) -> None:
        self.items.pop((session, repo), None)


def propose(st: RepoState, check: str, scope: list[str] | None, text: dict[str, str]) -> dict[str, Any]:
    p = make_proposal(st.files, check, scope)
    st.seq += 1
    p.update(id=f"P-{st.seq}", state="blocked" if p["blast"]["blocked"] else "proposed", text=text,
             base={k: hashlib.sha256(st.files.get(k, "").encode()).hexdigest() for k in p["files"]})
    st.proposals[p["id"]] = p
    return public(p)


def public(p: dict[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in p.items() if k not in ("files", "base")}


def approve(st: RepoState, pid: str, approver: str) -> dict[str, Any]:
    p = st.proposals.get(pid)
    if p is None:
        raise KeyError(pid)
    if p["state"] == "blocked":
        raise Forbidden(f"blast radius {p['blast']['instances']} exceeds the limit of {LIMIT}; propose a smaller slice")
    approver = approver.strip()[:40]
    if not approver:
        raise ValueError("approver name required")
    if p["state"] == "applied":
        raise Conflict("already applied")
    p.update(state="approved", approver=approver)
    return public(p)


def apply(st: RepoState, pid: str) -> dict[str, Any]:
    p = st.proposals.get(pid)
    if p is None:
        raise KeyError(pid)
    if p["state"] != "approved":
        raise Conflict("approval required before apply")
    for k, h in p["base"].items():
        if hashlib.sha256(st.files.get(k, "").encode()).hexdigest() != h:
            raise Conflict("repository changed since this proposal; propose again")
    before = assess(st.files)
    st.files = {**st.files, **p["files"]}
    after = assess(st.files)
    ids_before = {f["check"] for f in before["findings"]}
    ids_after = {f["check"] for f in after["findings"]}
    p["state"] = "applied"
    entry = {
        "n": len(st.audit) + 1, "time": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "proposal": pid,
        "check": p["check"], "approver": p["approver"], "diff_sha256": p["diff_sha256"],
        "plan": p["blast"]["plan_line"], "blast": p["blast"]["instances"],
        "score_before": before["score"], "score_after": after["score"],
        "finding_cleared": p["check"] not in ids_after, "introduced": sorted(ids_after - ids_before),
        "remaining_findings": len(ids_after),
    }
    st.audit.append(entry)
    return {"applied": True, "audit": entry, "assessment": after}
