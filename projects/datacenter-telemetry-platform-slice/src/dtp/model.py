"""Published data model with an explicit version history. v1 stays served by a projection of v2."""

from __future__ import annotations

VERSIONS = [
    {
        "version": 1,
        "released": "2026-01",
        "fields": ["id", "name", "kind", "site"],
        "note": "flat asset list; kind is site|hall|rack; site is the owning site id",
    },
    {
        "version": 2,
        "released": "2026-06",
        "fields": ["id", "name", "type", "parent_id", "path", "capacity_kw"],
        "note": "hierarchy (parent_id, path) and capacity added; kind renamed to type; site derived from path[0]",
        "migration": "additive plus one rename; v1 clients keep working through the /v1 projection until sunset",
        "sunset_v1": "2027-06",
    },
]

POINT_METRICS = {"temp_c": "C", "power_kw": "kW", "humidity_pct": "%"}


def asset_v2(row, path: list[str]) -> dict:
    id_, parent, type_, name, cap, _ = row
    return {"id": id_, "name": name, "type": type_, "parent_id": parent, "path": path, "capacity_kw": cap}


def asset_v1(v2: dict) -> dict:
    return {"id": v2["id"], "name": v2["name"], "kind": v2["type"], "site": v2["path"][0]}


def compatible(v1: dict, v2: dict) -> list[str]:
    """Return what a v1 client would lose against the v2 projection; empty means compatible."""
    return [f for f in VERSIONS[0]["fields"] if f not in asset_v1(v2) or asset_v1(v2)[f] != v1.get(f)]
