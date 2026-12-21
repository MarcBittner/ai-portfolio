from __future__ import annotations

from .builds import BY_ID as BUILD
from .perf import BY_ID as WL
from .perf import measure
from .races import CASE_BY_ID, explore

FIXES = {
    "dirty_sync": ("Replace the per-round bitmap scan with a dirty ring",
                   "Cost then follows the number of dirtied pages, not guest memory size."),
    "mmu_lock_stall": ("Clear the dirty log in chunks outside the lock hold",
                       "Write-protect in bounded batches so a vCPU fault never waits on a "
                       "whole-slot pass."),
    "device_state": ("Pre-save device state while the guest still runs",
                     "Only the delta is saved inside the downtime window."),
    "page_copy": ("Compress or multi-stream the send loop",
                  "Link and memcpy bound: more streams, then zero-page detection."),
}


def write(build_id: str, workload_id: str, case_id: str) -> dict:
    b, w, c = BUILD[build_id], WL[workload_id], CASE_BY_ID[case_id]
    m = measure(w, b)
    r = explore(case_id, b)
    top = m["tail_bottleneck"]
    title, how = FIXES[top["phase"]]
    d = m["downtime_ms"]
    sections = [
        ("Problem",
         f"On {b.label} ({b.id}) a {w.mem_gib:g} GiB guest migrates with p99 downtime "
         f"{d['p99']} ms and p99.9 {d['p999']} ms against a {w.downtime_limit_ms:g} ms limit; "
         f"{m['slo_miss_pct']}% of runs miss it and {m['converged_pct']}% converge."),
        ("Evidence",
         f"The slowest 1% of runs gain {top['lift_points']} points of downtime share in "
         f"`{top['phase']}` over the median half: {top['path']}. Tail shares: {m['tail_share']}."),
        ("Correctness finding",
         (f"{c.title} ({c.subsystem}): {r['failing']} of {r['schedules']} schedules corrupt "
          f"the destination; shortest reproducer: {' -> '.join(r['reproducer']['order'])}."
          if r["reproducer"] else
          f"{c.title} ({c.subsystem}): all {r['schedules']} schedules keep the destination "
          f"consistent on this build.")),
        ("Proposal", f"{title}. {how}"),
        ("Validation plan",
         "Re-run this matrix on every candidate build; the interleaving search must stay at "
         "zero failing schedules, p99 downtime must drop under the limit, and the tail share "
         "of the named phase must fall below the median-half share."),
        ("Risks",
         "Model constants come from a calibration run per kernel family; re-fit them on real "
         "hardware before trusting an absolute number. Ratios between builds are the signal."),
    ]
    return {"title": f"Design note: {title.lower()}", "build": b.id, "workload": w.id,
            "sections": [{"heading": h, "body": t} for h, t in sections]}
