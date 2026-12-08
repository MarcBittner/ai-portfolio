"""Framework coverage: which controls an automated check can support, given the connected systems."""

from __future__ import annotations

from typing import Any

from .catalog import FRAMEWORKS, TESTS


def connected(c: dict[str, Any]) -> set[str]:
    return {s["connector"] for s in c["systems"] if s["connector"]}


def coverage(c: dict[str, Any], framework: str, usable: set[str] | None = None) -> dict[str, Any]:
    """usable: test ids that ran cleanly; None means every test whose connector is connected."""
    fw = FRAMEWORKS[framework]
    conn = connected(c)
    rows = []
    for cid, title in fw["controls"].items():
        supporting = [t for t, d in TESTS.items() if cid in d["controls"][framework]]
        have = [t for t in supporting if TESTS[t]["connector"] in conn and (usable is None or t in usable)]
        missing = sorted({TESTS[t]["connector"] for t in supporting} - conn)
        rows.append(
            {
                "control": cid,
                "title": title,
                "status": "automated" if have else "manual",
                "tests": have,
                "unlock": missing if not have else [],
            }
        )
    auto = sum(1 for r in rows if r["status"] == "automated")
    return {
        "framework": framework,
        "name": fw["name"],
        "controls": rows,
        "automated": auto,
        "total": len(rows),
        "pct": round(100 * auto / len(rows)),
    }
