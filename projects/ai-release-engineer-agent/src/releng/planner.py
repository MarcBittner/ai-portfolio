"""Change proposals, lockfile check, blast-radius gate, approval and simulated apply."""

from __future__ import annotations

import copy
from dataclasses import dataclass, field
from datetime import UTC, datetime

from releng.data import (
    MAX_CHANGED,
    MAX_DISTURBED_PCT,
    MAX_MAJOR_BUMPS,
    SEVERITY_RANK,
    Env,
    content_hash,
    load,
)
from releng.detect import advisories_for, detect
from releng.versions import is_major_bump, vt

CONTENT_FIELDS = {"version", "hash", "lock_hash"}


def apply_ops(env: Env, ops: list[dict]) -> None:
    for op in ops:
        p = env.pkgs[op["pkg"]]
        if op["field"] == "hash":
            p.lock_hash = p.sbom_hash = op["to"]
        else:
            setattr(p, op["field"], op["to"])


def lock_check(env: Env, ops: list[dict]) -> list[dict]:
    """Checks each touched package, as it would be after the change, against the registry
    catalog and the reproducible hash. Nothing unattested or unreproducible gets through."""
    after = copy.deepcopy(env)
    apply_ops(after, ops)
    rows = []
    for name in dict.fromkeys(op["pkg"] for op in ops):
        p = after.pkgs[name]
        entry = after.catalog_entry(name, p.version)
        why = []
        if entry is None:
            why.append(f"version {p.version} is not in the registry catalog")
        elif not entry["attested"]:
            why.append(f"version {p.version} has no signed attestation")
        if p.lock_hash != content_hash(name, p.version):
            why.append("lock hash does not match the reproducible build")
        if p.sbom_hash != p.lock_hash:
            why.append("SBOM hash does not match the lock hash")
        if not p.attested:
            why.append(f"source '{p.source}' is unattested")
        rows.append({"pkg": name, "version": p.version, "hash": p.lock_hash[:12],
                     "source": p.source, "attested": p.attested, "ok": not why,
                     "why": why})
    return rows


def blast_radius(env: Env, ops: list[dict]) -> dict:
    changed = list(dict.fromkeys(op["pkg"] for op in ops))
    rebuilt: set[str] = set()
    for n in {op["pkg"] for op in ops if op["field"] in CONTENT_FIELDS}:
        rebuilt |= env.dependents(n)
    rebuilt -= set(changed)
    majors = sum(1 for op in ops if op["field"] == "version"
                 and is_major_bump(op["from"], op["to"]))
    pct = round(100 * (len(changed) + len(rebuilt)) / len(env.pkgs), 1)
    reasons = []
    if len(changed) > MAX_CHANGED:
        reasons.append(f"{len(changed)} packages in one change (limit {MAX_CHANGED})")
    if pct > MAX_DISTURBED_PCT:
        reasons.append(f"{pct}% of the closure rebuilt (limit {MAX_DISTURBED_PCT:.0f}%)")
    if majors > MAX_MAJOR_BUMPS:
        reasons.append(f"{majors} major version bump(s); majors need their own review")
    return {"changed": len(changed), "rebuilt": len(rebuilt),
            "rebuilt_names": sorted(rebuilt), "closure": len(env.pkgs), "pct": pct,
            "majors": majors, "ok": not reasons, "reasons": reasons}


@dataclass
class Change:
    id: str
    title: str
    resolves: list[str]
    ops: list[dict]
    blast: dict
    provenance: list[dict]
    status: str = "proposed"
    origin: str = "agent"

    @property
    def blocked(self) -> list[str]:
        return self.blast["reasons"] + [f"{r['pkg']}: {w}" for r in self.provenance
                                        for w in r["why"]]

    def diff(self) -> list[str]:
        lines = []
        for pkg in dict.fromkeys(op["pkg"] for op in self.ops):
            lines.append(f"  pkg/{pkg}:")
            for op in (o for o in self.ops if o["pkg"] == pkg):
                f, a, b = op["field"], op["from"], op["to"]
                if "hash" in f:
                    a, b = str(a)[:12], str(b)[:12]
                lines += [f"-   {f}: {a}", f"+   {f}: {b}"]
        return lines

    def to_dict(self) -> dict:
        return {"id": self.id, "title": self.title, "resolves": self.resolves,
                "ops": self.ops, "blast": self.blast, "provenance": self.provenance,
                "status": self.status, "origin": self.origin, "diff": self.diff(),
                "blocked": self.blocked}


def _min_attested(env: Env, name: str, at_least: str, strictly_above: bool = False) -> str | None:
    cands = [e["version"] for e in env.catalog[name] if e["attested"]
             and (vt(e["version"]) > vt(at_least) if strictly_above
                  else vt(e["version"]) >= vt(at_least))]
    return min(cands, key=vt) if cands else None


def _upgrade_ops(env: Env, name: str, to: str) -> list[dict]:
    p, entry = env.pkgs[name], env.catalog_entry(name, to)
    ops = [{"pkg": name, "field": "version", "from": p.version, "to": to},
           {"pkg": name, "field": "hash", "from": p.lock_hash, "to": content_hash(name, to)}]
    if entry and entry["source"] != p.source:
        ops.append({"pkg": name, "field": "source", "from": p.source, "to": entry["source"]})
    if entry and entry["attested"] != p.attested:
        ops.append({"pkg": name, "field": "attested", "from": p.attested,
                    "to": entry["attested"]})
    return ops


def _plan_package(env: Env, name: str, ids: set[str]) -> tuple[str, list[dict]] | None:
    p = env.pkgs[name]
    target = p.version
    note = []
    advs = advisories_for(env, name)
    if advs:
        fixed = max((a["fixed"] for a in advs), key=vt)
        got = _min_attested(env, name, fixed)
        if got is None:
            return None
        target = got
        note.append("(" + ", ".join(a["id"] for a in advs) + ")")
    elif "no-provenance" in ids and not (env.catalog_entry(name, p.version) or {}).get("attested"):
        got = _min_attested(env, name, p.version, strictly_above=True)
        if got is None:
            return None
        target = got
    ops: list[dict] = []
    if target != p.version:
        ops += _upgrade_ops(env, name, target)
        title = f"Upgrade {name} {p.version} to {target} " + " ".join(note)
    else:
        entry = env.catalog_entry(name, p.version) or {}
        want = content_hash(name, p.version)
        if p.lock_hash != want:
            ops.append({"pkg": name, "field": "lock_hash", "from": p.lock_hash, "to": want})
        if p.sbom_hash != want:
            ops.append({"pkg": name, "field": "sbom_hash", "from": p.sbom_hash, "to": want})
        if not p.attested and entry.get("attested"):
            ops += [{"pkg": name, "field": "source", "from": p.source, "to": entry["source"]},
                    {"pkg": name, "field": "attested", "from": False, "to": True}]
        title = ("Rebuild {0} {1} and re-record its lock hash" if "hash-mismatch" in ids
                 else "Re-fetch {0} {1} from the signed cache").format(name, p.version)
    if "unpinned" in ids:
        ops.append({"pkg": name, "field": "spec", "from": p.spec, "to": f"={target}"})
        if not ops[:-1]:
            title = f"Pin {name} to {target}"
    return title.strip(), ops


def plan(env: Env) -> list[Change]:
    """One change per package: findings that share a package share a fix."""
    by_pkg: dict[str, set[str]] = {}
    worst: dict[str, int] = {}
    for f in detect(env):
        by_pkg.setdefault(f["pkg"], set()).add(f["id"])
        worst[f["pkg"]] = min(worst.get(f["pkg"], 9), SEVERITY_RANK[f["severity"]])
    changes = []
    for name in sorted(by_pkg, key=lambda n: (worst[n], n)):
        got = _plan_package(env, name, by_pkg[name])
        if got is None or not got[1]:
            continue
        title, ops = got
        changes.append(Change(f"C{len(changes) + 1}", title, sorted(by_pkg[name]), ops,
                              blast_radius(env, ops), lock_check(env, ops)))
    return changes


def custom_change(env: Env, names: list[str], n: int) -> Change:
    """Hand-written proposal: move the named packages to the newest version the catalog has."""
    if len(set(names)) != len(names) or any(x not in env.pkgs for x in names):
        raise ValueError("unknown package in request")
    ops = []
    for name in names:
        latest = max((e["version"] for e in env.catalog[name]), key=vt)
        if vt(latest) > vt(env.pkgs[name].version):
            ops += _upgrade_ops(env, name, latest)
    if not ops:
        raise ValueError("every named package is already at the newest version")
    return Change(f"X{n}", f"Move {len({o['pkg'] for o in ops})} packages to the newest "
                  "version", [], ops, blast_radius(env, ops), lock_check(env, ops),
                  origin="manual")


@dataclass
class Session:
    env: Env = field(default_factory=load)
    changes: dict[str, Change] = field(default_factory=dict)
    audit: list[dict] = field(default_factory=list)
    manual: int = 0

    def log(self, action: str, change_id: str, detail: str = "") -> None:
        self.audit.append({"seq": len(self.audit) + 1,
                           "ts": datetime.now(UTC).strftime("%H:%M:%S"),
                           "action": action, "change": change_id, "detail": detail})

    def analyze(self) -> list[dict]:
        self.changes = {c.id: c for c in plan(self.env)}
        found = detect(self.env)
        self.log("analyze", "-", f"{len(found)} findings, {len(self.changes)} changes proposed")
        return found

    def approve(self, cid: str) -> Change:
        c = self.changes[cid]
        if c.status != "proposed":
            raise PermissionError(f"{cid} is {c.status}; only a proposed change can be approved")
        if c.blocked:
            raise PermissionError(f"{cid} blocked: " + "; ".join(c.blocked))
        c.status = "approved"
        self.log("approve", cid, c.title)
        return c

    def apply(self, cid: str) -> Change:
        c = self.changes[cid]
        if c.status != "approved":
            raise PermissionError(f"{cid} is {c.status}: approval is required before apply")
        apply_ops(self.env, c.ops)
        c.status = "applied"
        self.log("apply (simulated)", cid, f"{len(c.ops)} field changes")
        return c

    def propose(self, names: list[str]) -> Change:
        self.manual += 1
        c = custom_change(self.env, names, self.manual)
        self.changes[c.id] = c
        self.log("propose", c.id, f"{c.title}; " + ("blocked" if c.blocked else "gate pass"))
        return c
