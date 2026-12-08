"""One call that runs generate, validate and diagnose for a customer plus config patches."""

from __future__ import annotations

from typing import Any

from . import build, data, diagnose, standards


def run(cid: str, patches: dict[str, Any] | None = None) -> dict[str, Any]:
    c = data.customer(cid, patches)
    bundle = build.generate(c)
    result = standards.validate_bundle(bundle)
    causes = diagnose.diagnose(c, result["violations"])
    return {"customer": c, "bundle": bundle, **result, "causes": causes}


def converge(cid: str, patches: dict[str, Any] | None = None, limit: int = 8) -> dict[str, Any]:
    """Apply every proposed patch until the validator passes; returns the steps taken."""
    patches = dict(patches or {})
    steps = []
    for _ in range(limit):
        r = run(cid, patches)
        if r["ready"]:
            return {"ready": True, "patches": patches, "steps": steps}
        batch = {}
        for cause in r["causes"]:
            batch.update(cause["patch"])
        if not batch:
            break
        steps.append({"rules": sorted({c["rule"] for c in r["causes"]}), "patch": batch})
        patches.update(batch)
    return {"ready": False, "patches": patches, "steps": steps}
