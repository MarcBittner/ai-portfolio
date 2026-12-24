"""Which workspaces take a new module version by themselves, following HashiCorp's go-version rules."""

from __future__ import annotations

import re

Version = tuple[int, int, int]
EXACT = re.compile(r"v?(\d{1,9})\.(\d{1,9})\.(\d{1,9})")
RULE = re.compile(r"\s*(~>|>=|<=|!=|=|>|<|)\s*v?(\d{1,9}(?:\.\d{1,9}){0,2})\s*")


class BadVersion(ValueError):
    pass


def parse(text: str) -> Version:
    m = EXACT.fullmatch(text.strip())
    if not m:
        raise BadVersion(f"{text!r} is not a version such as 3.3.0")
    return int(m[1]), int(m[2]), int(m[3])


def show(version: Version) -> str:
    return ".".join(map(str, version))


def step(version: Version, kind: str) -> Version:
    major, minor, patch = version
    return {"patch": (major, minor, patch + 1), "minor": (major, minor + 1, 0), "major": (major + 1, 0, 0)}[kind]


def kind(old: Version, new: Version) -> str:
    return "major" if new[0] != old[0] else "minor" if new[1] != old[1] else "patch"


def accepts(rule: str, version: Version) -> bool:
    return all(_one(part, version) for part in rule.split(","))


def _one(part: str, version: Version) -> bool:
    m = RULE.fullmatch(part)
    if not m:
        raise BadVersion(f"{part.strip()!r} is not a version rule this tool can read")
    op = m[1]
    given = [int(x) for x in m[2].split(".")]
    full = tuple(given + [0] * (3 - len(given)))
    if op == "~>":
        # Only the last number given may grow. With a single number, "~> 3", nothing is held fixed.
        return version >= full and list(version[: len(given) - 1]) == given[:-1]
    return {"": version == full, "=": version == full, "!=": version != full, ">": version > full,
            ">=": version >= full, "<": version < full, "<=": version <= full}[op]


def pickup(source: str | None, rule: str | None, version: Version) -> tuple[str, str]:
    """Returns auto or manual, and the reason. Terraform's lock file does not lock modules."""
    if source and ("?ref=" in source or "&ref=" in source):
        ref = re.split(r"[?&]ref=", source)[1].split("&")[0]
        return "manual", f"pinned to ref {ref}"
    if rule is None:
        return "auto", "no version rule, so every run takes the newest"
    if accepts(rule, version):
        return "auto", f"{rule} accepts {show(version)}"
    return "manual", f"{rule} does not accept {show(version)}"
