"""Exports to a dependency graph. Every edge keeps the file and line that proves it."""

from __future__ import annotations

import csv
import io
import json
import re
from dataclasses import dataclass, field
from datetime import date

MAX_ASSETS = 300


class ExportError(ValueError):
    pass


@dataclass
class Asset:
    id: str
    kind: str
    name: str
    description: str
    annual_cost: int
    change_cost: int
    support_ends: date
    objective: str


@dataclass
class Graph:
    assets: dict[str, Asset]
    edges: dict[tuple[str, str], str] = field(default_factory=dict)  # (consumer, provider) -> evidence
    unresolved: list[str] = field(default_factory=list)

    def direct_dependents(self, x: str) -> list[str]:
        return sorted(a for a, b in self.edges if b == x)

    def direct_dependencies(self, x: str) -> list[str]:
        return sorted(b for a, b in self.edges if a == x)

    def _walk(self, x: str, step) -> dict[str, list[str]]:
        paths = {x: [x]}
        queue = [x]
        for node in queue:
            for nxt in step(node):
                if nxt not in paths:
                    paths[nxt] = paths[node] + [nxt]
                    queue.append(nxt)
        del paths[x]
        return paths

    def impact(self, x: str) -> dict[str, list[str]]:
        return self._walk(x, self.direct_dependents)

    def needs(self, x: str) -> dict[str, list[str]]:
        return self._walk(x, self.direct_dependencies)


def parse(inventory_csv: str, settings: str, state_json: str) -> Graph:
    assets: dict[str, Asset] = {}
    try:
        for row in csv.DictReader(io.StringIO(inventory_csv.strip())):
            a = Asset(row["id"].strip(), row["kind"].strip(), row["name"].strip(), row["description"].strip(),
                      int(row["annual_cost_usd"]), int(row["change_cost_usd"]),
                      date.fromisoformat(row["support_ends"].strip()), (row.get("objective") or "").strip())
            if not re.fullmatch(r"[A-Za-z0-9_.-]{1,60}", a.id):
                raise ExportError(f"bad asset id {a.id!r}")
            assets[a.id] = a
    except (KeyError, ValueError, TypeError, AttributeError, csv.Error) as exc:
        raise ExportError(f"inventory: {exc}") from exc
    if not assets or len(assets) > MAX_ASSETS:
        raise ExportError(f"inventory needs 1 to {MAX_ASSETS} assets")
    g = Graph(assets)

    section = None
    for n, line in enumerate(settings.splitlines(), 1):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("[") and line.endswith("]"):
            section = line[1:-1]
            if section not in assets:
                g.unresolved.append(f"settings line {n}: unknown system {section}")
        elif section in assets and "=" in line:
            host = re.search(r"(?://|@)([A-Za-z0-9_.-]+)", line.split("=", 1)[1])
            if not host:
                continue
            if host[1] not in assets:
                g.unresolved.append(f"settings line {n}: {section} points at unknown host {host[1]}")
            elif host[1] != section:
                g.edges.setdefault((section, host[1]), f"settings line {n}: {line}")

    try:
        for res in json.loads(state_json or '{"resources": []}')["resources"]:
            for dep in res["depends_on"]:
                if res["id"] in assets and dep in assets:
                    g.edges.setdefault((res["id"], dep), f"state: {res['id']}.depends_on includes {dep}")
                else:
                    g.unresolved.append(f"state: {res['id']} -> {dep} not in inventory")
    except (KeyError, TypeError, json.JSONDecodeError) as exc:
        raise ExportError(f"state: {exc}") from exc
    return g
