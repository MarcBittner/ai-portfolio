"""One visitor's workspace: versions, proposals, and a hash-chained audit log."""

from __future__ import annotations

import difflib
import hashlib
import itertools
import time
from collections import OrderedDict
from dataclasses import dataclass, field

from . import ops, planner
from .jsx import Node, dumps, parse
from .render import render_document
from .sample import SAMPLE_SOURCE

ROLES = ("designer", "engineer")


def digest(s: str) -> str:
    return hashlib.sha256(s.encode()).hexdigest()[:12]


@dataclass
class Item:
    index: int
    op: dict
    summary: str
    status: str
    code: str
    reason: str


@dataclass
class Proposal:
    id: str
    prompt: str
    role: str
    plan: planner.Plan
    items: list[Item]
    decided: bool = False


@dataclass
class Workspace:
    stack: list[str] = field(default_factory=lambda: [SAMPLE_SOURCE])
    audit: list[dict] = field(default_factory=list)
    proposals: OrderedDict[str, Proposal] = field(default_factory=OrderedDict)
    _ids: itertools.count = field(default_factory=itertools.count)

    @property
    def source(self) -> str:
        return self.stack[-1]

    @property
    def root(self) -> Node:
        return parse(self.source)

    def log(self, kind: str, role: str, **data: object) -> None:
        prev = self.audit[-1]["hash"] if self.audit else "genesis"
        entry = {
            "seq": len(self.audit) + 1,
            "at": time.strftime("%H:%M:%S", time.gmtime()),
            "kind": kind,
            "role": role,
            **data,
            "prev": prev,
        }
        entry["hash"] = digest(prev + repr(sorted((k, repr(v)) for k, v in entry.items() if k != "at")))
        self.audit.append(entry)

    def verify_chain(self) -> bool:
        prev = "genesis"
        for e in self.audit:
            body = {k: v for k, v in e.items() if k not in ("hash",)}
            if e["prev"] != prev or e["hash"] != digest(
                prev + repr(sorted((k, repr(v)) for k, v in body.items() if k != "at"))
            ):
                return False
            prev = e["hash"]
        return True

    def propose(self, prompt: str, role: str, plan: planner.Plan) -> Proposal:
        root = self.root
        items: list[Item] = []
        working = root
        for i, op in enumerate(plan.ops):
            res = ops.apply(working, op, role)
            summary = ops.describe(op) if isinstance(op, dict) and "kind" in op else str(op)
            if res.ok:
                working = res.root  # type: ignore[assignment]
            items.append(Item(i, op, summary, "ok" if res.ok else "blocked", res.code, res.reason))
        pid = f"p{next(self._ids) + 1}"
        prop = Proposal(pid, prompt, role, plan, items)
        self.proposals[pid] = prop
        while len(self.proposals) > 20:
            self.proposals.popitem(last=False)
        self.log(
            "propose",
            role,
            prompt=prompt,
            planner=plan.kind,
            tier=plan.tier,
            proposal=pid,
            ops=[f"{it.status}:{it.code}:{it.summary}" for it in items],
            notes=plan.notes,
        )
        return prop

    def preview(self, prop: Proposal, accept: list[int]) -> tuple[Node, list[dict], set[str]]:
        """Apply the accepted, valid operations in order; report any that cannot apply."""
        tree = self.root
        skipped: list[dict] = []
        touched: set[str] = set()
        for it in prop.items:
            if it.index not in accept:
                continue
            if it.status != "ok":
                skipped.append({"index": it.index, "reason": it.reason})
                continue
            res = ops.apply(tree, it.op, prop.role)
            if not res.ok:
                skipped.append(
                    {"index": it.index, "reason": f"depends on a change you did not accept: {res.reason}"}
                )
                continue
            tree = res.root  # type: ignore[assignment]
            touched.add(res.touched)
        return tree, skipped, touched

    def decide(self, prop: Proposal, accept: list[int]) -> dict:
        tree, skipped, _ = self.preview(prop, accept)
        before = self.source
        after = dumps(tree)
        applied = [
            it.index
            for it in prop.items
            if it.index in accept and it.status == "ok" and it.index not in {s["index"] for s in skipped}
        ]
        prop.decided = True
        if after != before:
            self.stack.append(after)
        self.log(
            "accept" if applied else "reject",
            prop.role,
            proposal=prop.id,
            prompt=prop.prompt,
            applied=applied,
            rejected=[it.index for it in prop.items if it.index not in applied],
            before=digest(before),
            after=digest(self.source),
        )
        return {"applied": applied, "skipped": skipped}

    def undo(self, role: str) -> bool:
        if len(self.stack) < 2:
            return False
        before = self.source
        self.stack.pop()
        self.log("undo", role, before=digest(before), after=digest(self.source))
        return True

    def reset(self, role: str) -> None:
        self.stack = [SAMPLE_SOURCE]
        self.proposals.clear()
        self.log("reset", role, after=digest(SAMPLE_SOURCE))


def diff_lines(before: str, after: str) -> list[str]:
    return list(
        difflib.unified_diff(before.splitlines(), after.splitlines(), "before", "after", lineterm="", n=2)
    )


def view(root: Node, changed: set[str] | None = None) -> str:
    return render_document(root, changed)


class Store:
    def __init__(self, cap: int = 300):
        self.cap = cap
        self._d: OrderedDict[str, Workspace] = OrderedDict()

    def get(self, sid: str) -> Workspace:
        sid = (sid or "anon")[:64]
        ws = self._d.get(sid)
        if ws is None:
            ws = self._d[sid] = Workspace()
            while len(self._d) > self.cap:
                self._d.popitem(last=False)
        self._d.move_to_end(sid)
        return ws
