from __future__ import annotations

from . import checks, cost, fixes, render
from .spec import dump, parse


def _view(s) -> dict:
    files = render.render(s)
    return {
        "clouds": s.clouds,
        "spec_yaml": dump(s),
        "findings": checks.spec_findings(s),
        "artifact_findings": checks.artifact_findings(files),
        "cost": cost.evaluate(s),
        "parity": checks.parity(files),
        "files": files,
    }


def review(text: str) -> dict:
    s = parse(text)
    req = _view(s)
    prop = fixes.propose(s)
    proposed = _view(prop["spec"])
    ids = [f["id"] for f in req["findings"]]
    return {"name": s.name, "requested": req, "proposed": proposed, "applied": prop["applied"], "finding_ids": ids, "left_ids": [f["id"] for f in prop["left"]]}
