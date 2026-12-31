"""The cut of Microsoft's published permissions list, and how a call is looked up in it."""

import json
from importlib import resources

from .callpath import normalize

DATA = json.loads(resources.files("permcheck").joinpath("data/graph-permissions.json").read_text())
PERMISSIONS: dict = DATA["permissions"]


def lookup(call: str) -> dict[str, bool]:
    """Permission name to "marked least privileged" for one call. Empty means the list has no entry."""
    key = " ".join(normalize(call))
    return {name: p["calls"][key] for name, p in PERMISSIONS.items() if key in p["calls"]}


def access(name: str) -> str:
    """Names follow resource.operation.constraint; only Read and ReadBasic operations are read only."""
    return "reads" if name.split(".")[1] in ("Read", "ReadBasic") else "changes"
