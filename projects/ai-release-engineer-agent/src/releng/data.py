"""Loads the environment from four documents: manifest, SBOM, recorded lockfile and the
advisory feed, plus a catalog of the versions the registry offers with their provenance."""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass, field
from pathlib import Path

ENV_DIR = Path(__file__).parent / "env"

MAX_CHANGED = 3
MAX_DISTURBED_PCT = 60.0
MAX_MAJOR_BUMPS = 0
SEVERITY_RANK = {"critical": 0, "high": 1, "medium": 2}


def content_hash(name: str, version: str) -> str:
    """Stand-in for a reproducible build: the same name and version always hash the same."""
    return hashlib.sha256(f"{name}@{version}".encode()).hexdigest()


@dataclass
class Pkg:
    name: str
    ecosystem: str
    spec: str | None
    version: str
    sbom_hash: str
    lock_hash: str
    source: str
    attested: bool
    deps: list[str] = field(default_factory=list)

    @property
    def direct(self) -> bool:
        return self.spec is not None

    def to_dict(self) -> dict:
        return asdict(self) | {"direct": self.direct}


@dataclass
class Env:
    pkgs: dict[str, Pkg]
    catalog: dict[str, list[dict]]
    advisories: list[dict]

    def dependents(self, name: str) -> set[str]:
        """Everything that must rebuild when `name` changes: the reverse transitive closure."""
        seen: set[str] = set()
        todo = [name]
        while todo:
            cur = todo.pop()
            for p in self.pkgs.values():
                if cur in p.deps and p.name not in seen:
                    seen.add(p.name)
                    todo.append(p.name)
        return seen

    def catalog_entry(self, name: str, version: str) -> dict | None:
        return next((e for e in self.catalog.get(name, []) if e["version"] == version), None)


def read_docs(directory: Path = ENV_DIR) -> dict:
    return {n: json.loads((directory / f"{n}.json").read_text())
            for n in ("manifest", "sbom", "lock", "catalog", "advisories")}


def build(docs: dict) -> Env:
    specs = docs["manifest"]["dependencies"]
    deps = {d["ref"]: d["dependsOn"] for d in docs["sbom"]["dependencies"]}
    locked = {p["name"]: p for p in docs["lock"]["packages"]}
    pkgs = {}
    for c in docs["sbom"]["components"]:
        n = c["name"]
        lk = locked[n]
        pkgs[n] = Pkg(n, c["purl"].split("/")[0].removeprefix("pkg:"), specs.get(n),
                      lk["version"], c["hashes"][0]["content"], lk["hash"], lk["source"],
                      lk["attested"], deps.get(n, []))
    return Env(pkgs, docs["catalog"], docs["advisories"])


def load(directory: Path = ENV_DIR) -> Env:
    return build(read_docs(directory))
