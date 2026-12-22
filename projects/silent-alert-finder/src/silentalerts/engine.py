"""Follows each alert's metric from the scrape job, through the collector, into Mimir, and says where it stops."""

from __future__ import annotations

import os
import re
from pathlib import Path

import yaml

from .fleet import Cluster, samples

CONFIG = Path(os.environ.get("CONFIG_DIR", Path(__file__).resolve().parents[2] / "config"))
LAYER_ORDER = ("global", "cloud", "env", "region", "cluster")


def load_layers() -> dict:
    return yaml.safe_load((CONFIG / "layers.yaml").read_text())


def load_rules() -> dict:
    return yaml.safe_load((CONFIG / "alerts.yaml").read_text())


def layer_blocks(layers: dict, c: Cluster):
    keys = {"global": None, "cloud": c.cloud, "env": c.env, "region": c.region, "cluster": c.name}
    for level in LAYER_ORDER:
        key = keys[level]
        block = layers.get(level, {}) if key is None else layers.get(level, {}).get(key)
        if block:
            yield (level if key is None else f"{level}.{key}"), block


def effective(layers: dict, c: Cluster) -> dict:
    """Merged settings, remembering which layer set each value."""
    out = {"tenant": None, "sample_limit": None, "scrape": {}, "drop": {}, "keep": {}}
    for source, block in layer_blocks(layers, c):
        for key in ("tenant", "sample_limit"):
            if key in block:
                out[key] = (block[key], source)
        for job in block.get("scrape", []):
            out["scrape"][job] = (True, source)
        for job in block.get("scrape_off", []):
            out["scrape"][job] = (False, source)
        for name, regex in (block.get("drop") or {}).items():
            out["drop"][name] = (regex, source)
        for metric in block.get("keep", []):
            out["keep"][metric] = source
    return out


def trace(cfg: dict, rule: dict, c: Cluster, rule_tenant: str) -> dict:
    """The four hops a metric makes before an alert can see it. The first failed hop wins."""
    job, metric = rule["job"], rule["metric"]
    hops: list[dict] = []

    def hop(step: str, ok: bool, detail: str, source: str) -> bool:
        hops.append({"step": step, "ok": ok, "detail": detail, "layer": source})
        return ok

    def result(cause: str | None, source: str | None = None) -> dict:
        return {"cluster": c.name, "rule": rule["name"], "ok": cause is None, "cause": cause,
                "layer": source, "hops": hops}

    scraped, src = cfg["scrape"].get(job, (False, "global"))
    if not hop("Scrape", scraped, f"job {job} is {'on' if scraped else 'switched off'}", src):
        return result("not scraped", src)

    kept = cfg["keep"].get(metric)
    if kept:
        hop("Relabel filter", True, f"{metric} is on the keep list", kept)
    else:
        for name, (regex, source) in cfg["drop"].items():
            # Prometheus relabel regexes are anchored at both ends.
            if re.fullmatch(regex, metric):
                hop("Relabel filter", False, f"{name} drops {metric} (regex {regex})", source)
                return result("dropped by collector", source)
        hop("Relabel filter", True, f"{metric} passes {len(cfg['drop'])} drop rule(s)", "global")

    limit, src = cfg["sample_limit"]
    size = samples(job, c)
    # Past sample_limit Prometheus fails the whole scrape, not only the extra samples.
    if not hop("Sample limit", size <= limit,
               f"one scrape of {job} returns {size:,} samples, sample_limit {limit:,}", src):
        return result("scrape over sample limit", src)

    tenant, src = cfg["tenant"]
    if not hop("Mimir tenant", tenant == rule_tenant,
               f"written to tenant '{tenant}', rules are evaluated in '{rule_tenant}'", src):
        return result("wrong tenant", src)
    return result(None)


def evaluate(layers: dict, fleet: list[Cluster], rules: dict) -> list[dict]:
    out = []
    for c in fleet:
        cfg = effective(layers, c)
        out.extend(trace(cfg, rule, c, rules["tenant"]) for rule in rules["rules"])
    return out
