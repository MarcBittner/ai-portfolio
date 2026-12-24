"""Turns a folder of plans and terragrunt.hcl files into units in the order they must be applied."""

from __future__ import annotations

import posixpath
from dataclasses import dataclass, field

from .plan import Plan, PlanError, parse_plan
from .terragrunt import HclError, UnitFile, parse_unit


@dataclass
class Unit:
    path: str
    plan: Plan | None
    file: UnitFile

    @property
    def name(self) -> str:
        return posixpath.basename(self.path)


@dataclass
class Estate:
    units: dict[str, Unit]
    waves: list[list[str]]
    ignored: list[str] = field(default_factory=list)


def load(files: dict[str, str]) -> Estate:
    clean = {posixpath.normpath(p.replace("\\", "/")).lstrip("/"): text for p, text in files.items()}
    hcl = {posixpath.dirname(p): t for p, t in clean.items() if posixpath.basename(p) == "terragrunt.hcl"}
    plans: dict[str, Plan] = {}
    ignored = []
    for path, text in sorted(clean.items()):
        if not path.endswith(".json"):
            if posixpath.basename(path) != "terragrunt.hcl":
                ignored.append(path)
            continue
        folder = posixpath.dirname(path)
        unit = folder if folder in hcl else path.removesuffix(".json")
        if unit in plans:
            raise PlanError(f"{folder} holds two plan files. Keep the one that belongs to this release.")
        try:
            plans[unit] = parse_plan(text)
        except PlanError as error:
            raise PlanError(f"{path}: {error}") from error
    if not plans:
        raise PlanError("No plan found. Add at least one file made with `terragrunt show -json <planfile>`.")

    parsed = {path: parse_unit(path, hcl[path]) for path in plans if path in hcl}
    units = {path: Unit(path, plan, parsed.get(path, UnitFile())) for path, plan in plans.items()}
    # A dependency without a plan stays visible, so that nothing downstream is cleared on a gap.
    for needed in {d for f in parsed.values() for d in f.depends_on} - set(units):
        units[needed] = Unit(needed, None, UnitFile())
    return Estate(units, _waves(units), ignored)


def _waves(units: dict[str, Unit]) -> list[list[str]]:
    waves, done = [], set()
    while len(done) < len(units):
        wave = sorted(p for p, u in units.items() if p not in done and set(u.file.depends_on) <= done)
        if not wave:
            stuck = ", ".join(sorted(set(units) - done))
            raise PlanError(f"These units depend on each other in a circle: {stuck}.")
        waves.append(wave)
        done |= set(wave)
    return waves


__all__ = ["Estate", "HclError", "PlanError", "Unit", "load"]
