"""Runs every sample draft through the gate: does the guidance file change what lands?"""

from __future__ import annotations

from . import gate
from .findings import FINDINGS


def run() -> dict:
    rows = []
    for f in FINDINGS:
        row = {"id": f["id"], "repo": f["repo"], "owner": f["owner"]}
        for kind in ("unguided", "guided"):
            row[kind] = len(gate.review(f[kind], f)["findings"])
        rows.append(row)
    return {
        "rows": rows,
        "ready": {kind: sum(r[kind] == 0 for r in rows) for kind in ("unguided", "guided")},
        "total": len(rows),
        "note": "Scored on hand-written sample drafts, so this shows how the measure works, not how good any model is.",
    }
