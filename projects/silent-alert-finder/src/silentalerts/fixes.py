"""One fix per root cause, applied as a config layer edit and shipped one Terraform stack run at a time."""

from __future__ import annotations

import copy
import re

from .engine import evaluate
from .fleet import Cluster

ENV_ORDER = ("dev", "staging", "prod")


def set_path(layers: dict, source: str) -> dict:
    if source == "global":
        return layers["global"]
    level, key = source.split(".", 1)
    return layers[level].setdefault(key, {})


def repair(layers: dict, source: str, cause: str, rules: dict) -> tuple[dict, str]:
    """Returns the edited layers and a one line description of the edit."""
    new = copy.deepcopy(layers)
    block = set_path(new, source)
    if cause == "not scraped":
        jobs = block.pop("scrape_off")
        return new, f"{source}: remove scrape_off {', '.join(jobs)}"
    if cause == "dropped by collector":
        read = sorted(
            r["metric"] for r in rules["rules"] if any(re.fullmatch(x, r["metric"]) for x in block["drop"].values())
        )
        block["keep"] = sorted({*block.get("keep", []), *read})
        return new, f"{source}: keep the cost drop, but except {', '.join(read)}"
    if cause == "wrong tenant":
        block.pop("tenant")
        return new, f"{source}: remove the tenant override"
    block["sample_limit"] = new["global"]["sample_limit"] * 2
    return new, f"{source}: raise sample_limit to {block['sample_limit']:,}"


def proposals(layers: dict, fleet: list[Cluster], rules: dict) -> list[dict]:
    groups: dict[tuple[str, str], list[dict]] = {}
    for r in evaluate(layers, fleet, rules):
        if not r["ok"]:
            groups.setdefault((r["layer"], r["cause"]), []).append(r)
    by_name = {c.name: c for c in fleet}
    out = []
    for (source, cause), blind in sorted(groups.items(), key=lambda kv: -len(kv[1])):
        _, edit = repair(layers, source, cause, rules)
        names = sorted({r["cluster"] for r in blind})
        out.append({
            "id": f"{source}|{cause}",
            "layer": source,
            "cause": cause,
            "edit": edit,
            "blind": len(blind),
            "alerts": sorted({r["rule"] for r in blind}),
            "stacks": plan_runs([by_name[n] for n in names]),
        })
    return out


def plan_runs(affected: list[Cluster]) -> list[dict]:
    """Run order: every dev stack, then staging, then prod one region at a time."""
    waves: dict[tuple[int, str], list[str]] = {}
    for c in affected:
        region = c.region if c.env == "prod" else ""
        waves.setdefault((ENV_ORDER.index(c.env), region), []).append(f"telemetry/{c.name}")
    return [
        {"env": ENV_ORDER[env], "region": region or "all regions", "stacks": sorted(stacks),
         "approval": ENV_ORDER[env] == "prod"}
        for (env, region), stacks in sorted(waves.items())
    ]


def apply(layers: dict, rules: dict, fix_ids: list[str]) -> dict:
    for fix_id in fix_ids:
        source, _, cause = fix_id.partition("|")
        layers, _ = repair(layers, source, cause, rules)
    return layers
