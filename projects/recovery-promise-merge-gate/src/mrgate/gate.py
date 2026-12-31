"""Compares what the main branch and a merge request would bring back after losing the region."""

import difflib

from . import view
from .errors import ReadError
from .fixes import Patch, options
from .verdict import Result, check

FILE_NAMES = {"terraform": "main.tf", "manifests": "manifests.yaml", "recovery": "recovery.yaml"}


def _check(files: dict) -> Result:
    return check(files["terraform"], files["manifests"], files["recovery"])


def diffs(before: dict, after: dict) -> list[dict]:
    found = []
    for key, name in FILE_NAMES.items():
        lines = list(
            difflib.unified_diff(
                before[key].splitlines(), after[key].splitlines(), f"a/{name}", f"b/{name}", lineterm="", n=2
            )
        )
        if lines:
            found.append({"file": name, "text": "\n".join(lines)})
    return found


def _loosened(base: Result, head: Result) -> dict[str, str]:
    """A merge request must not pass by changing the promise it is measured against."""
    now = {p.name: p for p in head.settings.promises}
    found = {}
    if (base.settings.lost_region, base.settings.recovery_region) != (
        head.settings.lost_region,
        head.settings.recovery_region,
    ):
        return {p.name: "The merge request changes which region is assumed lost." for p in base.settings.promises}
    for old in base.settings.promises:
        new = now.get(old.name)
        if new is None:
            found[old.name] = "The merge request removes this promise from recovery.yaml."
        elif new.back_within > old.back_within or new.lose_at_most > old.lose_at_most:
            found[old.name] = "The merge request loosens this promise in recovery.yaml."
        elif not set(old.services) <= set(new.services):
            found[old.name] = "The merge request takes a service out of this promise in recovery.yaml."
    return found


def compare(base_files: dict, head_files: dict) -> dict:
    base = _check(base_files)
    try:
        head = _check(head_files)
    except ReadError as error:
        raise ReadError(error.file, f"In the merge request: {error.message}", error.line) from error
    loosened = _loosened(base, head)
    after = {o.promise.name: o for o in head.promises}
    rows = []
    for old in base.promises:
        name = old.promise.name
        new = after.get(name)
        now = view.promise(new, head) if new else None
        if name in loosened:
            state = "broken"
        elif new.verdict == "kept":
            state = "holds" if old.verdict == "kept" else "fixed"
        else:
            state = "broken" if old.verdict == "kept" or _worse(old, new) else "was broken"
        rows.append(
            {
                "name": name,
                "state": state,
                "main": view.short(old),
                "mr": now,
                "loosened": loosened.get(name, ""),
            }
        )
    broken = [r for r in rows if r["state"] == "broken"]
    result = {"verdict": "blocked" if broken else "passed", "promises": rows, "diffs": diffs(base_files, head_files)}
    result["comment"] = comment(result, head.settings.lost_region)
    return result


def _worse(old, new) -> bool:
    if new.verdict == "never":
        return old.verdict != "never"
    return (new.minutes or 0) > (old.minutes or 0) or (new.loss or 0) > (old.loss or 0)


def comment(result: dict, region: str) -> str:
    rows = result["promises"]
    broken = [r for r in rows if r["state"] == "broken"]
    if broken:
        lines = [f"Recovery gate: BLOCKED. {len(broken)} of {len(rows)} promises break if {region} is lost."]
    else:
        lines = [f"Recovery gate: PASSED. No promise gets worse if {region} is lost."]
    for row in broken:
        said = row["loosened"] or row["mr"]["sentence"]
        lines.append(f"- {row['name']}: {said}")
        if row["loosened"]:
            continue
        causes = row["mr"]["causes"][:3]
        if not causes and row["mr"]["chain"]:
            step = max(row["mr"]["chain"], key=lambda s: s["end"] - s["start"])
            lines.append(f"  - Longest step: {step['title']} ({step['took']})")
        for cause in causes:
            where = f" ({cause['file']} line {cause['line']})" if cause["line"] else ""
            lines.append(f"  - {cause['text']}{where}")
    lines += [f"- Already broken on main, not caused here: {r['name']}" for r in rows if r["state"] == "was broken"]
    return "\n".join(lines)


def repair(head_files: dict) -> dict:
    """Adds the ready-made change for each gap the merge request leaves; one change per gap."""
    result = _check(head_files)
    chosen: dict = {}
    for fix in options(result, head_files["manifests"]):
        if fix.group not in chosen or fix.id.startswith("replica"):
            chosen[fix.group] = fix
    patch = Patch(result, head_files["manifests"], head_files["recovery"])
    for fix in chosen.values():
        fix.write(patch)
    after = {"terraform": patch.terraform(), "manifests": patch.manifests, "recovery": patch.recovery}
    return {"files": after, "added": [f.title for f in chosen.values()], "diffs": diffs(head_files, after)}
