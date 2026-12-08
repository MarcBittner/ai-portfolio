"""Offline eval: agent output against a hand-labelled answer key. No model involved.
The key is written by hand from the seeded problems and never derived from the detectors."""

from __future__ import annotations

import hashlib
import sys
from pathlib import Path

from releng.data import Env, content_hash, load
from releng.detect import detect
from releng.note import grounded
from releng.planner import Session

KEY_FINDINGS = {("vuln-direct", "tlskit"), ("vuln-transitive", "zstream"),
                ("unpinned", "api-server"), ("hash-mismatch", "pg-driver"),
                ("no-provenance", "web-ui")}
KEY_FIXES = {
    ("tlskit", "version", "3.0.9"), ("zstream", "version", "1.3.8"),
    ("api-server", "spec", "=0.112.0"),
    ("pg-driver", "lock_hash", hashlib.sha256(b"pg-driver@3.1.2").hexdigest()),
    ("web-ui", "attested", True),
}
KEY_NOT_FLAGGED = {"tf-aws-provider", "h11-lite", "ng-runtime"}
FLOORS = {"finding_recall": 1.0, "finding_precision": 1.0, "fix_accuracy": 0.8,
          "variant_accuracy": 1.0, "residual_findings": 0}


def _fixes(s: Session) -> set[tuple]:
    return {(o["pkg"], o["field"], o["to"]) for c in s.changes.values() for o in c.ops
            if o["field"] in ("version", "spec", "attested", "lock_hash")}


def variants() -> list[tuple[str, Env, set[tuple[str, str]]]]:
    """Mutated environments with their own labels, so detectors are scored on more than the seed."""
    out = []

    def make(name, mutate, expected):
        e = load()
        mutate(e)
        out.append((name, e, expected))

    def patched(e):
        for n, v in (("tlskit", "3.0.9"), ("zstream", "1.3.8")):
            e.pkgs[n].version = v
            e.pkgs[n].lock_hash = e.pkgs[n].sbom_hash = content_hash(n, v)
        e.pkgs["api-server"].spec = "=0.112.0"
        e.pkgs["pg-driver"].lock_hash = e.pkgs["pg-driver"].sbom_hash
        e.pkgs["web-ui"].attested = True

    def boundary(e):
        patched(e)
        e.pkgs["tlskit"].version = "3.0.8"
        e.pkgs["tlskit"].lock_hash = e.pkgs["tlskit"].sbom_hash = content_hash("tlskit", "3.0.8")

    def floating(e):
        patched(e)
        e.pkgs["cli-core"].spec = "^3.2.0"
        e.pkgs["tf-aws-provider"].spec = "~5.31.0"

    make("all five fixed: nothing left", patched, set())
    make("tlskit one patch below the fix", boundary, {("vuln-direct", "tlskit")})
    make("two more floating specs", floating,
         {("unpinned", "cli-core"), ("unpinned", "tf-aws-provider")})
    return out


def run() -> dict:
    s = Session()
    found = {(f["id"], f["pkg"]) for f in s.analyze()}
    tp = len(found & KEY_FINDINGS)
    hit = len(KEY_FIXES & _fixes(s))
    for c in s.changes.values():
        s.approve(c.id)
        s.apply(c.id)
    residual = detect(s.env)
    s2 = Session()
    s2.analyze()
    big = s2.propose(list(s2.env.pkgs))
    gate_blocks = bool(big.blocked)
    try:
        s2.approve(big.id)
        approve_blocked = False
    except PermissionError:
        approve_blocked = True
    try:
        s2.apply("C1")
        apply_needs_approval = False
    except PermissionError:
        apply_needs_approval = True
    guard_rejects, _ = grounded("Upgrade tlskit-ng to 9.9.9 to remove 4242 findings.",
                                "tlskit 3.0.7 to 3.0.9", s.env)
    vres = []
    for name, env, expected in variants():
        got = {(f["id"], f["pkg"]) for f in detect(env)}
        vres.append({"variant": name, "ok": got == expected, "expected": sorted(expected),
                     "got": sorted(got)})
    return {
        "finding_recall": round(tp / len(KEY_FINDINGS), 3),
        "finding_precision": round(tp / len(found), 3),
        "decoys_flagged": sorted(n for _, n in found if n in KEY_NOT_FLAGGED),
        "fix_accuracy": round(hit / len(KEY_FIXES), 3),
        "residual_findings": len(residual),
        "variants": vres,
        "variant_accuracy": round(sum(v["ok"] for v in vres) / len(vres), 3),
        "oversized_change_blocked": gate_blocks and approve_blocked,
        "apply_requires_approval": apply_needs_approval,
        "ungrounded_text_rejected": not guard_rejects,
    }


def check(r: dict) -> list[str]:
    bad = []
    for k in ("finding_recall", "finding_precision", "fix_accuracy", "variant_accuracy"):
        if r[k] < FLOORS[k]:
            bad.append(f"{k} {r[k]} < {FLOORS[k]}")
    if r["decoys_flagged"]:
        bad.append("decoys flagged: " + ", ".join(r["decoys_flagged"]))
    if r["residual_findings"] > FLOORS["residual_findings"]:
        bad.append(f"{r['residual_findings']} findings left after applying the plan")
    for k in ("oversized_change_blocked", "apply_requires_approval", "ungrounded_text_rejected"):
        if not r[k]:
            bad.append(f"{k} is false")
    return bad


def markdown(r: dict) -> str:
    rows = [
        ("problems found vs key (recall)", f"{r['finding_recall']:.0%}", "100%"),
        ("problems found vs key (precision)", f"{r['finding_precision']:.0%}", "100%"),
        ("fixes proposed vs key", f"{r['fix_accuracy']:.0%}", "80%"),
        ("mutated environments labelled correctly", f"{r['variant_accuracy']:.0%}", "100%"),
        ("findings left after applying the plan", r["residual_findings"], "0"),
        ("oversized change blocked", r["oversized_change_blocked"], "true"),
        ("apply refused without approval", r["apply_requires_approval"], "true"),
        ("ungrounded model text rejected", r["ungrounded_text_rejected"], "true"),
    ]
    lines = ["# Eval report (offline, deterministic)", "", "| check | result | floor |",
             "|---|---|---|"] + [f"| {a} | {b} | {c} |" for a, b, c in rows]
    lines += ["", "Decoys that must stay unflagged (patched, boundary, introduced later): "
              + ("FLAGGED " + ", ".join(r["decoys_flagged"]) if r["decoys_flagged"]
                 else "none flagged") + ".", ""]
    return "\n".join(lines)


if __name__ == "__main__":
    res = run()
    out = markdown(res)
    print(out)
    if "--write" in sys.argv:
        Path(__file__).resolve().parents[2].joinpath("eval-report.md").write_text(out)
    problems = check(res)
    if problems:
        print("GATE FAILED:", "; ".join(problems))
        sys.exit(1)
    print("gate: pass")
