"""One change through the gate, with a structured trace of every step."""
from __future__ import annotations

import hashlib
import time
from collections import deque
from typing import Any

from . import build, policy, review, sbom
from .graph import affected_targets
from .repo import BASE, BASE_SHA

TRACES: deque[dict] = deque(maxlen=50)
NOTIONAL_IN, NOTIONAL_OUT = 0.15 / 1e6, 0.60 / 1e6


def commit_of(tree: dict[str, str]) -> str:
    h = hashlib.sha1()  # noqa: S324  (identifier only, mirrors a git short sha)
    for p in sorted(tree):
        h.update(p.encode() + b"\0" + tree[p].encode())
    return h.hexdigest()[:7]


class Tracer:
    def __init__(self, name: str):
        self.name, self.spans, self.t0 = name, [], time.perf_counter()

    def span(self, step: str, detail: str, fn, **extra):
        t = time.perf_counter()
        out = fn()
        self.spans.append({"step": step, "ms": round((time.perf_counter() - t) * 1000, 2), "detail": detail, **extra})
        return out


_BASE_BUILDS = build.build_all(BASE)
_BASE_SBOM = {t: sbom.sbom(BASE, t) for t in _BASE_BUILDS}


def run(change: dict, tree: dict[str, str], visitor: str = "", use_llm: bool = False, record: bool = True) -> dict[str, Any]:
    tr = Tracer(change["id"])
    affected = tr.span("graph", "import graph -> affected release targets", lambda: affected_targets(BASE, tree))
    builds = tr.span("build", "digest each target in two environments", lambda: build.build_all(tree))
    changed_artifacts = [t for t in builds if builds[t]["a"] != _BASE_BUILDS.get(t, {}).get("a")]
    sboms: dict[str, Any] = {}

    def do_sbom():
        for t in changed_artifacts:
            new = sbom.sbom(tree, t)
            old = _BASE_SBOM.get(t, [])
            old_v = {(v["component"], v["version"]) for v in sbom.vulns(old)}
            sboms[t] = {"components": new, "diff": sbom.diff(old, new), "vulns_before": sbom.vulns(old), "vulns_after": sbom.vulns(new),
                        "new_vulns": [v for v in sbom.vulns(new) if (v["component"], v["version"]) not in old_v],
                        "new_denied": [c for c in new if c["denied"] and c["name"] not in {o["name"] for o in old}]}
    tr.span("sbom", "SBOM, advisory and licence delta per changed artifact", do_sbom)
    facts = {"affected": affected, "builds": builds, "changed_artifacts": changed_artifacts, "sbom": sboms}
    verdict = tr.span("policy", "hard gates, risk score, lane", lambda: policy.evaluate(change["agent"], BASE, tree, facts))
    commit = commit_of(tree)
    attestations = {}
    if verdict["lane"] != "BLOCK":
        def do_sign():
            for t in changed_artifacts:
                comps = sboms[t]["components"]
                attestations[t] = {"attestation": sbom.attest(builds[t]["a"], comps, commit, verdict["lane"]), "verify": None}
                attestations[t]["verify"] = sbom.verify(attestations[t]["attestation"], comps)
        tr.span("sign", "attestation signed over digest + SBOM hash + source", do_sign)
    rv_facts = {"files": verdict["stats"]["files"], "gates": verdict["gates"], "artifacts": changed_artifacts, "score": verdict["score"], "diff": verdict["stats"]["diff"]}
    note = tr.span("review", "review note", lambda: review.note(rv_facts, visitor, use_llm), model_requested=use_llm)
    toks = note["tokens"]
    tr.spans[-1].update({"tokens": toks, "notional_usd": round(toks * (NOTIONAL_IN + NOTIONAL_OUT) / 2, 6), "paid_usd": 0.0, "source": note["source"]})
    total = round((time.perf_counter() - tr.t0) * 1000, 2)
    trace = {"change": change["id"], "agent": change["agent"], "total_ms": total, "spans": tr.spans}
    if record:
        TRACES.append(trace)
    return {
        "id": change["id"], "agent": change["agent"], "title": change["title"], "base": BASE_SHA, "commit": commit,
        "affected": affected, "changed_artifacts": changed_artifacts, "builds": {t: {k: v for k, v in b.items()} for t, b in builds.items() if t in affected or t in changed_artifacts},
        "sbom": sboms, "attestations": attestations, "decision": {k: verdict[k] for k in ("lane", "why", "gates", "risk", "score", "review_owners")},
        "stats": verdict["stats"], "review": note, "trace": trace,
    }


def trace_summary() -> dict:
    t = list(TRACES)
    ms = sorted(x["total_ms"] for x in t)
    toks = sum(s.get("tokens", 0) for x in t for s in x["spans"])
    return {"runs": len(t), "p50_ms": ms[len(ms) // 2] if ms else 0, "max_ms": ms[-1] if ms else 0, "tokens": toks,
            "notional_usd": round(sum(s.get("notional_usd", 0) for x in t for s in x["spans"]), 6), "paid_usd": 0.0, "recent": t[-8:]}
