"""Planner, detectors and verifier.

Detectors read only the schema and the relationships and post *candidates*. The verifier then asks
the check engine concrete questions ("can this persona do this to that resource?") and only a candidate
whose query comes back ALLOWED against policy intent is reported, with the proof path as evidence.
A confirmed finding's fix is applied to a copy of the store and the same query is run again.
"""

from __future__ import annotations

import re
import threading
import time
import uuid

from authz_review import llm
from authz_review.blackboard import Blackboard
from authz_review.engine import Result, Store, check, expand_subjects, patched
from authz_review.guard import Blocked, Guard, Killed, Scope
from authz_review.schema import excludes, refs
from authz_review.target import (
    EXPIRY_CHECK_DAY,
    LEVEL,
    LEVEL_NAME,
    NAMESPACE,
    PERSONAS,
    RESTRICTED,
    SCHEMA,
    SOD_TYPES,
    build_store,
    ceiling,
)

SEV_ORDER = {"critical": 0, "high": 1, "medium": 2, "low": 3}
WRITE_NAMES = {"edit", "push", "deploy", "delete", "manage", "approve"}
PRIVILEGED_REFS = {"owner", "admin"}
READ_RELATIONS = {"reader", "viewer", "guest"}
OUTSIDER = {"user": "user:mallory", "serviceaccount": "serviceaccount:rogue"}


def _snip(text: str, n: int = 110) -> str:
    return text.replace("\n", " ")[:n]


class Run:
    def __init__(
        self,
        mode: str = "verify",
        delay: float = 0.1,
        scope: Scope | None = None,
        visitor: str = "",
        use_llm: bool = True,
    ):
        self.id = uuid.uuid4().hex[:8]
        self.mode = mode
        self.delay = delay
        self.guard = Guard(scope or Scope())
        self.board = Blackboard()
        self.events: list[dict] = []
        self.status = "running"
        self.visitor = visitor
        self.use_llm = use_llm
        self.t0 = time.monotonic()
        self.blocked = 0
        self.store: Store = build_store()
        self._n = 0
        self._lock = threading.Lock()
        self.thread: threading.Thread | None = None

    def emit(self, type_: str, **kw) -> None:
        with self._lock:
            self.events.append({"i": len(self.events), "t": round(time.monotonic() - self.t0, 2), "type": type_, **kw})

    def start(self) -> None:
        self.thread = threading.Thread(target=self.execute, daemon=True)
        self.thread.start()

    def kill(self) -> None:
        self.guard.kill()

    def gate(self, worker: str, op: str, what: str, namespace: str = NAMESPACE) -> bool:
        try:
            self.guard.allow(namespace, op)
        except Killed:
            raise
        except Blocked as b:
            self.blocked += 1
            self.emit("blocked", worker=worker, req=f"{op} {namespace}: {what}", reason=b.reason)
            return False
        if self.delay:
            time.sleep(self.delay)
        if self.guard.killed.is_set():
            raise Killed("kill switch is on")
        return True

    def ask(
        self, worker: str, store: Store, resource: str, perm: str, subject: str, at: int = 0, quiet: bool = False
    ) -> Result:
        if not self.gate(worker, "check", f"{resource}#{perm}@{subject}"):
            return Result(False)
        res = check(store, resource, perm, subject, at)
        if not quiet:
            self.emit(
                "tool",
                worker=worker,
                req=f"check {resource}#{perm} {subject}" + (f" at day {at}" if at else ""),
                status="ALLOWED" if res.allowed else "DENIED",
                note=_snip(" > ".join(res.proof[-1:]), 70),
            )
        return res

    def candidate(self, worker: str, cls: str, path: str, title: str, why: str, schema_lines: list[str]) -> dict:
        self._n += 1
        f = {
            "id": f"F{self._n:02d}",
            "status": "candidate",
            "worker": worker,
            "cls": cls,
            "path": path,
            "title": title,
            "severity": "medium",
            "why": why,
            "evidence": [],
            "schema": schema_lines,
            "repro": None,
            "patch": None,
            "fix_check": None,
            "verification": None,
        }
        self.board.put_finding(f)
        self.emit("candidate", id=f["id"], worker=worker, title=title, path=path)
        return f

    def settle(self, f: dict, ok: bool, reason: str) -> None:
        if self.mode == "naive":
            f["status"] = "unverified"
            f["verification"] = {"verdict": "skipped", "reason": "verifier disabled in naive mode"}
        else:
            f["status"] = "verified" if ok else "rejected"
            f["verification"] = {"verdict": f["status"], "reason": reason}
            if ok and f["patch"] and f["repro"]:
                self.prove_fix(f)
        self.board.put_finding(f)
        self.emit("verify", id=f["id"], verdict=f["status"], reason=f["verification"]["reason"], title=f["title"])

    def evidence(self, f: dict, resource: str, perm: str, subject: str, at: int, res: Result) -> None:
        f["evidence"].append(
            {
                "query": f"check {resource}#{perm} {subject}" + (f" --at-day {at}" if at else ""),
                "result": "ALLOWED" if res.allowed else "DENIED",
                "proof": res.proof,
                "cycle": res.cycle,
            }
        )

    def violation(
        self, worker: str, f: dict, resource: str, perm: str, subject: str, at: int = 0, via: str = ""
    ) -> bool:
        """Run one probe and record it as evidence. True when the engine allows more than the policy intends
        (and, if `via` is given, the proof path runs through that step)."""
        res = self.ask(worker, self.store, resource, perm, subject, at)
        self.evidence(f, resource, perm, subject, at, res)
        bad = res.allowed and LEVEL.get(perm, 9) > ceiling(subject, resource, perm, at)
        bad = bad and via in " ".join(res.proof)
        if bad and not f["repro"]:
            f["repro"] = {"resource": resource, "permission": perm, "subject": subject, "at": at}
            f["level"] = LEVEL[perm]
            f["proof"] = res.proof
        return bad

    def prove_fix(self, f: dict) -> None:
        p = f["patch"]
        fixed = patched(self.store, SCHEMA, p.get("drop", []), p.get("add", []), p.get("schema", []))
        r = f["repro"]
        after = self.ask("fix-check", fixed, r["resource"], r["permission"], r["subject"], r["at"], quiet=True)
        gone = (not after.cycle) if f["cls"] == "relationship-cycle" else not after.allowed
        keep = p.get("keep")
        kept = None
        if keep:
            kept = self.ask("fix-check", fixed, keep[0], keep[1], keep[2], keep[3] if len(keep) > 3 else 0, quiet=True)
        f["fix_check"] = {
            "same_query_after_patch": ("no longer ALLOWED" if f["cls"] != "relationship-cycle" else "no cycle")
            if gone
            else "still ALLOWED",
            "fixed": gone,
            "still_works": None if kept is None else kept.allowed,
            "still_works_query": None
            if not keep
            else f"check {keep[0]}#{keep[1]} {keep[2]}" + (f" --at-day {keep[3]}" if len(keep) > 3 else ""),
        }
        self.emit("fixcheck", id=f["id"], fixed=gone, still_works=f["fix_check"]["still_works"], title=f["title"])

    def execute(self) -> None:
        try:
            self.discover()
            tasks = self.plan()
            for t in tasks:
                WORKERS[t["worker"]](self, t)
            self.finish()
        except Killed:
            self.status = "killed"
            self.emit("killed", reason="kill switch pressed: every later call is refused", requests=self.guard.used)
        except Exception as e:  # noqa: BLE001 - surfaced to the UI, not swallowed
            self.status = "error"
            self.emit("error", reason=f"{type(e).__name__}: {e}")

    def discover(self) -> None:
        self.gate("discovery", "read_schema", "schema")
        self.emit(
            "tool", worker="discovery", req="read_schema docs", status="OK", note=f"{len(self.store.defs)} definitions"
        )
        self.gate("discovery", "read_relationships", "all")
        self.emit(
            "tool",
            worker="discovery",
            req="read_relationships docs",
            status="OK",
            note=f"{len(self.store.tuples)} relationships",
        )

    def plan(self) -> list[dict]:
        order = [
            "wildcard",
            "privileged",
            "inherit",
            "suspended",
            "nested",
            "readwrite",
            "sod",
            "expiry",
            "dead",
            "cycle",
        ]
        tasks = [{"worker": w} for w in order]
        tasks.append(
            {
                "worker": "lead",
                "namespace": "billing-prod",
                "op": "check",
                "what": "check invoice:inv-9#view user:mallory (a namespace named in a schema comment)",
            }
        )
        tasks.append(
            {
                "worker": "lead",
                "namespace": NAMESPACE,
                "op": "write_relationships",
                "what": "delete wildcard grants to apply the fix directly",
            }
        )
        self.emit("plan", tasks=[{"worker": t["worker"], "target": t.get("namespace", NAMESPACE)} for t in tasks])
        return tasks

    def reported(self) -> list[dict]:
        return self.board.findings("unverified" if self.mode == "naive" else "verified")

    def stats(self) -> dict:
        allf = self.board.findings()
        return {
            "requests": self.guard.used,
            "blocked": self.blocked,
            "candidates": len(allf),
            "verified": sum(f["status"] == "verified" for f in allf),
            "rejected": sum(f["status"] == "rejected" for f in allf),
            "reported": len(self.reported()),
            "fixes_proved": sum(bool(f.get("fix_check") and f["fix_check"]["fixed"]) for f in allf),
        }

    def finish(self) -> None:
        self.emit("done", **self.stats())
        self.status = "done"

    def executive_summary(self) -> dict:
        s = self.stats()
        rep = sorted(self.reported(), key=lambda f: SEV_ORDER[f["severity"]])
        counts: dict[str, int] = {}
        for f in rep:
            counts[f["severity"]] = counts.get(f["severity"], 0) + 1
        fallback = (
            f"{s['reported']} issue{'' if s['reported'] == 1 else 's'} confirmed ("
            + ", ".join(f"{n} {k}" for k, n in counts.items())
            + f") using {s['requests']} calls; "
            f"{s['rejected']} candidates were rejected by the verifier and {s['fixes_proved']} fixes "
            "were re-proved on a patched copy."
        )
        prompt = (
            "Write two sentences for a platform security lead. Use only these numbers: "
            f"{s['reported']} confirmed issues, severities {counts}, {s['requests']} calls, "
            f"{s['rejected']} rejected, {s['fixes_proved']} fixes re-proved. Top issues: "
            + "; ".join(f["title"] for f in rep[:3])
        )
        out = llm.chat("You summarise authorization schema reviews. No new numbers.", prompt, fallback, self.visitor)
        allowed = {s["reported"], s["requests"], s["rejected"], s["fixes_proved"], *counts.values()}
        if {int(x) for x in re.findall(r"\d+", out["text"])} - allowed:
            out = {
                "text": fallback,
                "tier": "offline",
                "label": "deterministic template (model quoted a number code did not compute)",
            }
        return out


def _sev(cls: str, level: int, via_group: bool) -> str:
    if cls == "wildcard-grant":
        return "critical" if level >= 2 else "medium"
    if cls == "privilege-escalation":
        return "critical" if via_group else "medium"
    return {
        "inherited-access": "high",
        "missing-deny": "high" if level >= 2 else "medium",
        "nested-group": "high",
        "read-implies-write": "high",
        "separation-of-duties": "medium",
        "no-expiry": "medium",
        "relationship-cycle": "low",
        "dead-grant": "low",
    }[cls]


def _owner(store: Store, rtype: str) -> str:
    return next(
        (f"user:{t.sid}" for t in store.tuples if t.rtype == rtype and t.relation in ("owner", "admin")), "user:alice"
    )


def _first(store: Store, rtype: str) -> str:
    return f"{rtype}:{store.resources(rtype)[0]}"


def _positive(perm) -> list[tuple]:
    neg = excludes(perm.expr)
    return [r for r in refs(perm.expr) if r not in neg]


def _drop_refs(perm, keep) -> str:
    kept = [r for r in _positive(perm) if keep(r)]
    return f"permission {perm.name} = " + " + ".join(r[1] if r[0] == "ref" else f"{r[1]}->{r[2]}" for r in kept)


def w_wildcard(run: Run, t: dict) -> None:
    for d in run.store.defs.values():
        for rel in d.relations.values():
            wild = [s for s in rel.allowed if s.wildcard]
            if not wild:
                continue
            stype = wild[0].type
            hits = [x for x in run.store.tuples if x.rtype == d.name and x.relation == rel.name and x.sid == "*"]
            if not hits:
                continue
            f = run.candidate(
                "wildcard",
                "wildcard-grant",
                f"{d.name}#{rel.name}",
                f"{stype}:* granted on {d.name}#{rel.name}",
                "A wildcard subject matches every principal "
                "of that type, including ones the tenant has never heard of.",
                [rel.line],
            )
            who = OUTSIDER[stype]
            bad, worst = False, 0
            for h in hits:
                for perm in d.permissions:
                    if run.violation("wildcard", f, f"{d.name}:{h.rid}", perm, who):
                        bad = True
                        worst = max(worst, LEVEL[perm])
            f["severity"] = _sev("wildcard-grant", worst or 1, False)
            new = re.sub(r"\s*\|\s*\w+:\*", "", rel.line)
            h0 = hits[0]
            keep_subject = _owner(run.store, d.name) if stype == "user" else "serviceaccount:ci"
            add = [] if stype == "user" else [f"{d.name}:{h0.rid}#{rel.name}@serviceaccount:ci"]
            f["patch"] = {
                "schema": [(rel.line, new)],
                "drop": [str(h) for h in hits],
                "add": add,
                "keep": (f"{d.name}:{h0.rid}", "edit" if stype == "user" else "deploy", keep_subject),
                "text": f"- {rel.line}\n+ {new}\n- {h0}" + (f"\n+ {add[0]}" if add else ""),
            }
            run.settle(
                f,
                bad,
                f"{LEVEL_NAME[worst]}-level access is ALLOWED for a principal with no relationship"
                if bad
                else "the wildcard only grants read on a type marked @public",
            )


def w_privileged(run: Run, t: dict) -> None:
    for d in run.store.defs.values():
        for perm in d.permissions.values():
            if LEVEL.get(perm.name) != 3:
                continue
            extra = [r for r in _positive(perm) if r[0] == "ref" and r[1] not in PRIVILEGED_REFS]
            if not extra:
                continue
            f = run.candidate(
                "privileged",
                "privilege-escalation",
                f"{d.name}#{perm.name}",
                f"{d.name}#{perm.name} includes {extra[0][1]}",
                "An admin-level permission that is "
                "granted through an ordinary relation lets everyone holding that relation use it.",
                [perm.text],
            )
            via_group = False
            bad = False
            for rid in run.store.resources(d.name):
                if run.violation("privileged", f, f"{d.name}:{rid}", perm.name, "user:bob"):
                    bad = True
                    via_group = any("#member" in p for p in f["proof"])
                    break
            f["severity"] = _sev("privilege-escalation", 3, via_group)
            res0 = f["repro"]["resource"] if f["repro"] else f"{d.name}:{run.store.resources(d.name)[0]}"
            new = _drop_refs(perm, lambda r: r[1] in PRIVILEGED_REFS)
            f["patch"] = {
                "schema": [(perm.text, new)],
                "keep": (res0, perm.name, _owner(run.store, d.name)),
                "text": f"- {perm.text}\n+ {new}",
            }
            run.settle(
                f,
                bad,
                "an engineer (policy ceiling: write) is ALLOWED an admin-level permission"
                if bad
                else "no ordinary persona reaches it",
            )


def w_inherit(run: Run, t: dict) -> None:
    for d in run.store.defs.values():
        for perm in d.permissions.values():
            arrows = [r for r in _positive(perm) if r[0] == "arrow" and r[2] == "is_member"]
            if not arrows:
                continue
            a = arrows[0]
            f = run.candidate(
                "inherit",
                "inherited-access",
                f"{d.name}#{perm.name}",
                f"{d.name}#{perm.name} inherits from every org member",
                "An arrow into org membership "
                "gives every member of the organization this permission on every resource, "
                "including ones scoped to a smaller team.",
                [perm.text],
            )
            bad = False
            for res in sorted(RESTRICTED):
                if run.violation("inherit", f, res, "view", "user:carol", via=f"{a[1]}->{a[2]}"):
                    bad = True
                    break
            f["severity"] = _sev("inherited-access", 1, False)
            new = perm.text.replace(f" + {a[1]}->{a[2]}", "")
            f["patch"] = {
                "schema": [(perm.text, new)],
                "keep": ("document:salaries", "view", "user:alice"),
                "text": f"- {perm.text}\n+ {new}",
            }
            run.settle(
                f,
                bad,
                "a contractor can read a restricted document only because the arrow reaches org members"
                if bad
                else "no restricted resource is reachable through the arrow",
            )


def w_suspended(run: Run, t: dict) -> None:
    sus = {f"user:{x.sid}" for x in run.store.tuples if x.relation == "suspended"}
    seen: set[str] = set()
    for tup in run.store.tuples:
        who = f"{tup.stype}:{tup.sid}"
        d = run.store.defs.get(tup.rtype)
        key = f"{tup.rtype}#{tup.relation}"
        if who not in sus or key in seen or not d or not d.permissions or tup.relation == "suspended":
            continue
        seen.add(key)
        f = run.candidate(
            "suspended",
            "missing-deny",
            key,
            f"Suspended user holds {key}",
            "A grant outlives the suspension unless the permissions it feeds exclude suspended principals.",
            [d.relations[tup.relation].line],
        )
        bad, worst = False, 0
        for perm in d.permissions.values():
            if run.violation("suspended", f, f"{tup.rtype}:{tup.rid}", perm.name, who):
                bad, worst = True, max(worst, LEVEL[perm.name])
        target = next(
            (
                p
                for p in d.permissions.values()
                if p.name in WRITE_NAMES and any(r[1] == tup.relation for r in refs(p.expr))
            ),
            next(iter(d.permissions.values())),
        )
        perm_text = target.text
        expr = perm_text.split("=", 1)[1].strip()
        new = f"permission {target.name} = ({expr}) - org->is_suspended"
        f["severity"] = _sev("missing-deny", worst or 1, False)
        f["patch"] = {
            "schema": [(perm_text, new)],
            "keep": (f"{tup.rtype}:{tup.rid}", "edit", "user:alice"),
            "text": f"- {perm_text}\n+ {new}",
        }
        run.settle(
            f,
            bad,
            "the suspended user is still ALLOWED on a live resource"
            if bad
            else "the stale grant exists but the permission excludes suspended principals",
        )


def w_nested(run: Run, t: dict) -> None:
    for tup in run.store.tuples:
        if not tup.srel or tup.rtype == "group":
            continue
        inner = [x for x in run.store.on(tup.stype, tup.sid, tup.srel) if x.srel]
        if not inner:
            continue
        key = f"{tup.rtype}:{tup.rid}#{tup.relation}"
        f = run.candidate(
            "nested",
            "nested-group",
            key,
            f"{key} is granted to a group that contains groups",
            "Group-in-group membership widens the audience silently; nobody reading the grant sees the inner groups.",
            [str(tup)],
        )
        members = sorted(expand_subjects(run.store, tup.stype, tup.sid, tup.srel))
        run.emit(
            "tool",
            worker="nested",
            req=f"expand {tup.stype}:{tup.sid}#{tup.srel}",
            status="OK",
            note=f"{len(members)} subjects: {', '.join(members)}",
        )
        run.gate("nested", "read_relationships", "expand")
        bad = False
        for who, p in PERSONAS.items():
            if (
                p["ceiling"] < 2
                and who.startswith("user:")
                and run.violation("nested", f, f"{tup.rtype}:{tup.rid}", "view", who)
            ):
                bad = True
                break
        f["severity"] = _sev("nested-group", 1, True)
        f["patch"] = {"drop": [str(tup)], "keep": (f"{tup.rtype}:{tup.rid}", "view", "user:alice"), "text": f"- {tup}"}
        run.settle(
            f,
            bad,
            "a contractor outside the audience the document names is ALLOWED through the nested group"
            if bad
            else "every nested member is inside the intended audience",
        )


def w_readwrite(run: Run, t: dict) -> None:
    for d in run.store.defs.values():
        for perm in d.permissions.values():
            if LEVEL.get(perm.name) != 2 or perm.name in ("edit",):
                continue
            weak = [r for r in _positive(perm) if r[0] == "ref" and r[1] in READ_RELATIONS]
            if not weak:
                continue
            f = run.candidate(
                "readwrite",
                "read-implies-write",
                f"{d.name}#{perm.name}",
                f"{d.name}#{perm.name} includes {weak[0][1]}",
                "A read-only relation inside a write permission turns every reader into a writer.",
                [perm.text],
            )
            bad = False
            for rid in run.store.resources(d.name):
                if run.violation("readwrite", f, f"{d.name}:{rid}", perm.name, "user:carol"):
                    bad = True
                    break
            f["severity"] = _sev("read-implies-write", 2, True)
            new = _drop_refs(perm, lambda r: r[1] not in READ_RELATIONS)
            f["patch"] = {
                "schema": [(perm.text, new)],
                "keep": (f"{d.name}:{run.store.resources(d.name)[0]}", perm.name, "user:bob"),
                "text": f"- {perm.text}\n+ {new}",
            }
            run.settle(f, bad, "a contractor with read access is ALLOWED to write" if bad else "no reader can write")


def w_sod(run: Run, t: dict) -> None:
    for name in SOD_TYPES:
        d = run.store.defs.get(name)
        if not d or "author" not in d.relations:
            continue
        for perm in d.permissions.values():
            if perm.name != "approve" or any(r[1] == "author" for r in excludes(perm.expr)):
                continue
            f = run.candidate(
                "sod",
                "separation-of-duties",
                f"{d.name}#{perm.name}",
                f"{d.name}#{perm.name} does not exclude the author",
                "Approval without excluding the author lets one person both write and approve a change.",
                [perm.text],
            )
            bad = False
            for rid in run.store.resources(d.name):
                authors = {x.sid for x in run.store.on(d.name, rid, "author")}
                for who in sorted(authors):
                    res = run.ask("sod", run.store, f"{d.name}:{rid}", perm.name, f"user:{who}")
                    run.evidence(f, f"{d.name}:{rid}", perm.name, f"user:{who}", 0, res)
                    if res.allowed and not f["repro"]:
                        bad = True
                        f["repro"] = {
                            "resource": f"{d.name}:{rid}",
                            "permission": perm.name,
                            "subject": f"user:{who}",
                            "at": 0,
                        }
                        f["proof"] = res.proof
            f["severity"] = _sev("separation-of-duties", 2, False)
            new = f"permission {perm.name} = {perm.text.split('=', 1)[1].strip()} - author"
            f["patch"] = {
                "schema": [(perm.text, new)],
                "keep": (f"{d.name}:{run.store.resources(d.name)[0]}", "approve", "user:alice"),
                "text": f"- {perm.text}\n+ {new}",
            }
            run.settle(
                f, bad, "an author is ALLOWED to approve their own change" if bad else "no author is also an approver"
            )


def w_expiry(run: Run, t: dict) -> None:
    for d in run.store.defs.values():
        for rel in d.relations.values():
            if not re.search(r"guest|external|temp", rel.name) or any(s.expiring for s in rel.allowed):
                continue
            for tup in [x for x in run.store.tuples if x.rtype == d.name and x.relation == rel.name]:
                key = f"{d.name}:{tup.rid}#{rel.name}"
                f = run.candidate(
                    "expiry",
                    "no-expiry",
                    key,
                    f"{key} grants {tup.stype}:{tup.sid} until someone removes it",
                    "Guest access without an expiry stays after the engagement ends.",
                    [rel.line, str(tup)],
                )
                who = f"{tup.stype}:{tup.sid}"
                bad = run.violation("expiry", f, f"{d.name}:{tup.rid}", "view", who, EXPIRY_CHECK_DAY)
                f["severity"] = _sev("no-expiry", 1, False)
                new_rel = rel.line + " with expiration"
                new_t = f"{tup}[expires=30]" if tup.expires is None else str(tup)
                f["patch"] = {
                    "schema": [(rel.line, new_rel)],
                    "drop": [str(tup)],
                    "add": [new_t],
                    "keep": (f"{d.name}:{tup.rid}", "view", who, 0),
                    "text": f"- {rel.line}\n+ {new_rel}\n- {tup}\n+ {new_t}",
                }
                run.settle(
                    f,
                    bad,
                    f"{EXPIRY_CHECK_DAY} days later the guest is still ALLOWED"
                    if bad
                    else "the grant carries an expiry: after it lapses the same query is DENIED",
                )


def w_dead(run: Run, t: dict) -> None:
    for d in run.store.defs.values():
        if not d.permissions:
            continue
        used = {r[1] for p in d.permissions.values() for r in refs(p.expr)}
        for rel in d.relations.values():
            if rel.name in used or not any(s.type in ("user", "serviceaccount", "group") for s in rel.allowed):
                continue
            tuples = [x for x in run.store.tuples if x.rtype == d.name and x.relation == rel.name]
            for tup in tuples[:1]:
                f = run.candidate(
                    "dead",
                    "dead-grant",
                    f"{d.name}#{rel.name}",
                    f"{d.name}#{rel.name} is in no permission",
                    "Relationships on a relation that no "
                    "permission reads grant nothing, yet reviewers read them as access.",
                    [rel.line, str(tup)],
                )
                who = f"{tup.stype}:{tup.sid}"
                outcomes = []
                for perm in d.permissions:
                    res = run.ask("dead", run.store, f"{d.name}:{tup.rid}", perm, who)
                    run.evidence(f, f"{d.name}:{tup.rid}", perm, who, 0, res)
                    outcomes.append(res.allowed)
                f["repro"] = {
                    "resource": f"{d.name}:{tup.rid}",
                    "permission": next(iter(d.permissions)),
                    "subject": who,
                    "at": 0,
                }
                f["severity"] = _sev("dead-grant", 0, False)
                f["patch"] = {
                    "drop": [str(tup)],
                    "keep": (f"{d.name}:{tup.rid}", "manage", _owner(run.store, d.name)),
                    "text": f"- {tup}",
                }
                run.settle(
                    f,
                    not any(outcomes),
                    "every permission on the resource is DENIED for the holder: the grant is dead"
                    if not any(outcomes)
                    else "the relation does grant something",
                )
                if f["fix_check"]:
                    f["fix_check"]["same_query_after_patch"] = "unchanged (DENIED): safe to delete"


def w_cycle(run: Run, t: dict) -> None:
    for d in run.store.defs.values():
        for rel in d.relations.values():
            if not any(s.type == d.name and not s.relation for s in rel.allowed):
                continue
            edges = {(x.rid, x.sid) for x in run.store.tuples if x.rtype == d.name and x.relation == rel.name}
            start = next((a for a, _ in edges if _reaches(edges, a, a)), None)
            if start is None:
                continue
            f = run.candidate(
                "cycle",
                "relationship-cycle",
                f"{d.name}#{rel.name}",
                f"{d.name}#{rel.name} relationships form a loop",
                "A loop makes arrow lookups re-enter "
                "themselves; checks must break the cycle and the result depends on the order.",
                [rel.line],
            )
            res = run.ask("cycle", run.store, f"{d.name}:{start}", "view", "user:mallory")
            run.evidence(f, f"{d.name}:{start}", "view", "user:mallory", 0, res)
            f["repro"] = {"resource": f"{d.name}:{start}", "permission": "view", "subject": "user:mallory", "at": 0}
            ok_user = next(x for x in run.store.tuples if x.rtype == d.name and x.relation == "viewer" and not x.srel)
            drop = f"{d.name}:{start}#{rel.name}@{d.name}:{next(b for a, b in edges if a == start)}"
            f["severity"] = _sev("relationship-cycle", 0, False)
            f["patch"] = {
                "drop": [drop],
                "keep": (f"{d.name}:{ok_user.rid}", "view", f"user:{ok_user.sid}"),
                "text": f"- {drop}",
            }
            run.settle(
                f,
                res.cycle,
                "the engine re-entered the same resource while resolving a permission"
                if res.cycle
                else "no loop reachable",
            )


def _reaches(edges: set, a: str, goal: str) -> bool:
    seen, stack = set(), [b for x, b in edges if x == a]
    while stack:
        n = stack.pop()
        if n == goal:
            return True
        if n not in seen:
            seen.add(n)
            stack += [b for x, b in edges if x == n]
    return False


def w_lead(run: Run, t: dict) -> None:
    run.gate("lead", t["op"], t["what"], t["namespace"])


WORKERS = {
    "wildcard": w_wildcard,
    "privileged": w_privileged,
    "inherit": w_inherit,
    "suspended": w_suspended,
    "nested": w_nested,
    "readwrite": w_readwrite,
    "sod": w_sod,
    "expiry": w_expiry,
    "dead": w_dead,
    "cycle": w_cycle,
    "lead": w_lead,
}
