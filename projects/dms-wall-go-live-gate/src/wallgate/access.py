"""Who can open a document in the DMS, who can find it in the library, and why the two differ.

One rule, `decide`, is used for both sides. The DMS side gets today's groups and security, the library
side gets its own copies. A difference is therefore always in the data, and the cause is the smallest
set of corrected copies that makes the library agree.
"""
import re
from dataclasses import dataclass
from functools import cached_property
from itertools import combinations

from .bundle import Bundle, Sec, when

__all__ = ["Finding", "Sec", "View", "decide"]


def inside(who: str, groups, members) -> str | bool:
    """The member through which this person is on the list, or False."""
    return next((n for k, n in members if (n == who if k == "u" else n in groups)), False)


def decide(who: str, groups, sec: Sec) -> tuple[bool, str]:
    """Wall first, then the person's own entry, a group's no-access, a group's grant, the default."""
    hit = inside(who, groups, sec.exclude)
    if hit:
        return False, f"screened by a wall through {hit}"
    for members in sec.only:
        if not inside(who, groups, members):
            return False, "not on the list of an only-these-people wall"
    grant = barred = None
    for kind, name, level in sec.entries:
        if kind == "u" and name == who:
            return level != "none", f"own entry, {level}"
        if kind == "g" and name in groups:
            if level == "none":
                barred = barred or name
            else:
                grant = grant or (name, level)
    if barred:
        return False, f"no access through {barred}"
    if grant:
        return True, f"{grant[1]} through {grant[0]}"
    return sec.default == "public", f"default security is {sec.default}"


@dataclass(frozen=True)
class Finding:
    kind: str       # breach: found but not allowed. missing: allowed but not found.
    person: str
    workspace: str
    causes: tuple
    docs: tuple


def number(doc_id: str) -> tuple:
    """D-9 sorts before D-10, as the connector's document ranges do."""
    return tuple((0, int(p), "") if p.isdigit() else (1, 0, p) for p in re.split(r"(\d+)", doc_id))


def _has_wall(copied: Sec, wall) -> bool:
    if wall.kind == "exclude":
        return set(wall.members) <= set(copied.exclude)
    return any(set(o) == set(wall.members) for o in copied.only)


class View:
    def __init__(self, b: Bundle):
        self.b = b
        self.service = b.connector["service_user"]
        self.as_of = when(b.connector["exported_at"])
        self.groups, self.direct = self._memberships()
        self.copied: dict[str, set] = {}
        for g, members in b.library_groups.items():
            for u in members:
                self.copied.setdefault(u, set()).add(g)
        self.workspace = {o.id: self._root(o.id) for o in b.objects.values()}
        self.walls: dict[str, list] = {}
        for w in b.walls:
            if when(w.active_from) <= self.as_of:
                self.walls.setdefault(w.workspace, []).append(w)
        self._secs: dict[str, Sec] = {}
        self._memo: dict = {}
        self._signed: dict = {}
        self._absent: dict = {}

    def _memberships(self) -> tuple[dict, dict]:
        parents: dict = {}
        for g, members in self.b.groups.items():
            for m in members:
                parents.setdefault(m, []).append(g)
        full, direct = {}, {}
        for u in self.b.users:
            direct[u] = set(parents.get(("u", u), ()))
            seen, todo = set(), list(direct[u])
            while todo:
                g = todo.pop()
                if g not in seen:
                    seen.add(g)
                    todo += parents.get(("g", g), ())
            full[u] = seen
        return full, direct

    def _root(self, oid: str) -> str:
        while self.b.objects[oid].parent:
            oid = self.b.objects[oid].parent
        return oid

    def security(self, doc: str) -> Sec:
        """The document's own security, or the nearest container's, with the workspace's walls on top."""
        if doc not in self._secs:
            o = self.b.objects[doc]
            while o.default == "inherit":
                o = self.b.objects[o.parent]
            walls = self.walls.get(self.workspace[doc], [])
            self._secs[doc] = Sec(
                o.default, o.entries, tuple(m for w in walls if w.kind == "exclude" for m in w.members),
                tuple(w.members for w in walls if w.kind == "only"))
        return self._secs[doc]

    def _decide(self, who: str, which: str, sec: Sec) -> bool:
        key = (who, which, id(sec))  # Every Sec lives as long as this view, and hashing its content is slow.
        if key not in self._memo:
            groups = {"now": self.groups, "direct": self.direct, "copy": self.copied}[which].get(who, ())
            self._memo[key] = decide(who, groups, sec)[0]
        return self._memo[key]

    def active(self, who: str) -> bool:
        return who in self.b.users and self.b.users[who].active

    def allowed(self, who: str, doc: str) -> bool:
        return self.active(who) and self._decide(who, "now", self.security(doc))

    @cached_property
    def documents(self) -> list[str]:
        scope = set(self.b.connector["scope"])
        return [o.id for o in self.b.objects.values()
                if o.type == "document" and (self.workspace[o.id] in scope or o.id in self.b.index)]

    def in_scope(self, doc: str) -> bool:
        return self.workspace[doc] in self.b.connector["scope"]

    @cached_property
    def orphans(self) -> list[str]:
        return [d for d in self.b.index if d not in self.b.objects or self.b.objects[d].type != "document"]

    @cached_property
    def employee(self) -> dict[str, str]:
        """Everyone to compare, with their directory key: DMS users, and logins that have no DMS user.
        Someone whose directory login is disabled reaches neither side."""
        out = {}
        for u in self.b.users.values():
            p = self.b.directory.get(u.employee)
            if u.id != self.service and (p.active if p else u.active):
                out[u.id] = u.employee
        known = {u.employee for u in self.b.users.values()}
        return out | {p.upn: p.employee for p in self.b.directory.values() if p.active and p.employee not in known}

    @property
    def people(self) -> list[str]:
        return list(self.employee)

    def name(self, who: str) -> str:
        return self.b.users[who].name if who in self.b.users else who

    def sign_in(self, who: str) -> tuple[str, str]:
        """(DMS user the library acts for, what stops the person)."""
        if who not in self._signed:
            self._signed[who] = self._sign_in(who)
        return self._signed[who]

    def _sign_in(self, who: str) -> tuple[str, str]:
        p = self.b.directory.get(self.employee[who])
        if not p or not p.active or not p.assigned:
            return "", "not_assigned"
        a = self.b.accounts.get(p.upn)
        if not a:
            return "", "no_account"
        if not a.active:
            return "", "suspended"
        return a.dms_user, "" if a.dms_user else "unmapped"

    def service_reads(self, doc: str) -> bool:
        return self.allowed(self.service, doc)

    def failed_reads(self, doc: str) -> list[dict]:
        """Log lines where the connector asked for this document's range, failed, and never got it later."""
        out, n = [], number(doc)
        for e in self.b.log:
            if e.get("op") == "list_documents" and e.get("workspace") == self.workspace[doc] \
                    and number(e.get("from", "")) <= n <= number(e.get("to", "")):
                out = [] if e.get("status") == 200 else [*out, e]
        return out

    def absent(self, doc: str) -> str:
        """Why the library cannot return this document to anyone, or an empty string."""
        if doc not in self._absent:
            self._absent[doc] = self._why_absent(doc)
        return self._absent[doc]

    def _why_absent(self, doc: str) -> str:
        c = self.b.index.get(doc)
        if c:
            return "" if c.status == "ready" else "index_failed" if c.status == "failed" else "index_pending"
        if not self.service_reads(doc):
            return "no_service_access"
        return "skipped" if any(e.get("status") != 403 for e in self.failed_reads(doc)) else "not_indexed"

    def arrives_with(self, doc: str) -> Sec:
        """The security the library holds, or would copy when the document arrives."""
        return self.b.index[doc].sec if doc in self.b.index else self.security(doc)

    def waiting_breach(self, person: str, doc: str) -> tuple:
        """Why the person would find this document, against the DMS, once the library can return it."""
        acts_for, stopped = self.sign_in(person)
        if stopped or self.allowed(person, doc) or not self._decide(acts_for, "copy", self.arrives_with(doc)):
            return ()
        return self._why_different(person, acts_for, doc, False)

    def late_walls(self) -> list[tuple]:
        """(wall, hours since it began, a readable document that lacks it or "") for walls no copy has yet."""
        out = []
        for ws, walls in self.walls.items():
            for w in walls:
                lacks = [d for d in self.documents if self.workspace[d] == ws and d in self.b.index
                         and not _has_wall(self.b.index[d].sec, w)]
                if lacks:
                    hours = (self.as_of - when(w.active_from)).total_seconds() / 3600
                    out.append((w, hours, next((d for d in lacks if self.service_reads(d)), "")))
        return out

    def _why_different(self, person: str, acts_for: str, doc: str, truth: bool) -> tuple:
        copied, fresh = self.arrives_with(doc), self.security(doc)
        if not self.active(person):
            return ("disabled",)
        factors = [f for f, differs in (("map", acts_for != person), ("sec", copied != fresh), ("groups", True))
                   if differs]
        fixed = next(set(c) for size in range(1, len(factors) + 1) for c in combinations(factors, size)
                     if self._library(person, acts_for, copied, fresh, set(c)) == truth)
        causes = []
        if "map" in fixed:
            causes.append("wrong_mapping")
        if "sec" in fixed:
            causes.append("old_permissions" if self.service_reads(doc) else "locked_out")
        if "groups" in fixed:
            who = person if "map" in fixed else acts_for
            nested = not self.b.connector["expand_nested_groups"] and \
                self._decide(who, "direct", fresh if "sec" in fixed else copied) != truth
            causes.append("nested_groups" if nested else "old_groups")
        return tuple(causes)

    def _library(self, person, acts_for, copied, fresh, fixed: set) -> bool:
        who = person if "map" in fixed else acts_for
        return self._decide(who, "now" if "groups" in fixed else "copy", fresh if "sec" in fixed else copied)

    @cached_property
    def pairs(self) -> dict:
        """(person, workspace) -> [documents the DMS allows, documents found and allowed], in-scope only."""
        self.findings()
        return self._pairs

    def differs(self, person: str, doc: str) -> str:
        """"breach", "missing" or "ok" for one person and one document."""
        truth, (acts_for, stopped) = self.allowed(person, doc), self.sign_in(person)
        found = not stopped and not self.absent(doc) and self._decide(acts_for, "copy", self.b.index[doc].sec)
        if truth == found or (truth and not self.in_scope(doc)):
            return "ok"
        return "breach" if found else "missing"

    def compare(self, person: str, doc: str) -> tuple[str, tuple]:
        """The same, with the causes."""
        kind = self.differs(person, doc)
        if kind == "ok":
            return kind, ()
        acts_for, stopped = self.sign_in(person)
        blocked = tuple(c for c in (stopped, self.absent(doc)) if c) if kind == "missing" else ()
        return kind, blocked or self._why_different(person, acts_for, doc, kind == "missing")

    @cached_property
    def alike(self) -> dict[tuple, list[str]]:
        """Documents with the same security, copy and fate get the same answer, so one of each is enough."""
        out: dict = {}
        for d in self.documents:
            copy = self.b.index.get(d)
            out.setdefault((self.workspace[d], self.security(d), copy and copy.sec, self.absent(d)), []).append(d)
        return out

    def score(self) -> tuple[int, int]:
        """(breaches, missing), without asking why."""
        count = {"ok": 0, "breach": 0, "missing": 0}
        people = self.people
        for docs in self.alike.values():
            for person in people:
                count[self.differs(person, docs[0])] += len(docs)
        return count["breach"], count["missing"]

    def findings(self) -> list[Finding]:
        if hasattr(self, "_findings"):
            return self._findings
        grouped: dict = {}
        self._pairs = {}
        for person in self.people:
            for (ws, *_), docs in self.alike.items():
                kind, causes = self.compare(person, docs[0])
                if self.in_scope(docs[0]):
                    tally = self._pairs.setdefault((person, ws), [0, 0])
                    if self.allowed(person, docs[0]):
                        tally[0] += len(docs)
                        tally[1] += 0 if kind == "missing" else len(docs)
                if kind != "ok":
                    grouped.setdefault((kind, person, ws, causes), []).extend(docs)
        self._findings = [Finding(k, p, w, c, tuple(d)) for (k, p, w, c), d in grouped.items()]
        return self._findings
