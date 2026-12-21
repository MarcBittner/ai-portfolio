from . import store

CAUSES = {
    "dropped-index": (
        "read",
        "The series query no longer has an index, so every read scans the whole points table. "
        "Restore the (run_id, metric, step) index or block the migration.",
    ),
    "rowwise-ingest": (
        "write",
        "Writes commit once per point instead of once per batch. "
        "Batch the insert in one transaction.",
    ),
    "refactor-only": ("read", "No behaviour change; nothing to fix."),
}


def conclusion(cand: str, result: dict, trace: dict | None) -> str:
    v = result["verdict"]
    head = (
        f"p95 {result['base_p95_ms']} ms -> {result['cand_p95_ms']} ms "
        f"({result['change_pct']:+}%, noise {result['noise_ms']} ms, z {result['z']})."
    )
    if v == "fail":
        cause = CAUSES.get(cand, ("", ""))[1]
        where = ""
        if trace and trace["dominant"]:
            top = next(s for s in trace["spans"] if s["name"] == trace["dominant"])
            where = f" The trace puts {top['share_pct']}% of the request in {top['name']}."
        return f"Block the merge. {head}{where} {cause}".strip()
    if v == "inconclusive":
        return f"Rerun before deciding. {head} The change is inside the run-to-run noise."
    if v == "faster":
        return f"Faster; update the baseline after merge. {head}"
    return f"Safe to merge. {head}"


def trace_kind(cand: str) -> str:
    return CAUSES.get(cand, ("read", ""))[0]


def known(cand: str) -> bool:
    return cand in store.VARIANTS
