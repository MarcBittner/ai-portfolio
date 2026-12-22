"""Application control rollout: see what Block mode would stop before turning it on."""

from . import data

BASE_PUBLISHERS = {"OpenCapture Foundation"}


def _rule_for(process, publisher):
    return f"publisher:{publisher}" if publisher else f"hash:{process}"


def preview(ring, allowed=()):
    if ring not in data.RINGS:
        raise KeyError(ring)
    in_scope = data.RINGS[: data.RINGS.index(ring) + 1]
    rows = []
    for host, host_ring, process, publisher, path, runs, note in data.EXECUTIONS:
        if host_ring not in in_scope:
            continue
        rule = _rule_for(process, publisher)
        permitted = publisher in BASE_PUBLISHERS or rule in allowed
        unwanted = process in data.UNWANTED
        verdict = "allowed" if permitted else "blocked_as_intended" if unwanted else "would_break_work"
        rows.append({"host": host, "ring": host_ring, "process": process, "publisher": publisher or "unsigned",
                     "path": path, "runs": runs, "note": note, "rule": rule, "verdict": verdict})
    breaking = sorted({r["process"] for r in rows if r["verdict"] == "would_break_work"})
    let_through = sorted({r["process"] for r in rows if r["verdict"] == "allowed" and r["process"] in data.UNWANTED})
    return {"ring": ring, "rings": in_scope, "rows": rows, "breaking": breaking, "unwanted_allowed": let_through,
            "ready": not breaking and not let_through}


def policy_document(ring, allowed=()):
    state = preview(ring, allowed)
    if not state["ready"]:
        blockers = state["breaking"] + state["unwanted_allowed"]
        raise ValueError("Cannot switch to Block: review " + ", ".join(blockers))
    return {"name": f"app-control-{ring}", "mode": "block", "scope_rings": state["rings"], "default": "deny",
            "allow": sorted({f"publisher:{p}" for p in BASE_PUBLISHERS} | set(allowed)),
            "rollback": "Set mode to monitor; no rule is removed"}
