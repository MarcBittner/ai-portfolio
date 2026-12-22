"""What a one-layer change does to every stack, and which gate each stack hits."""

import copy

from .fleet import ENVS, SCRAPE, SIZES, clusters, effective, layer_names
from .render import COMPONENTS

REPLACE_KEYS = {"nodes.size", "nodes.disk_gb"}
CHOICES = {"nodes.size": list(SIZES["gcp"]), "network.policy": ["default-deny", "audit"],
           "obs.scrape_interval": ["15s", "30s", "60s"], "alerts.for": ["1m", "5m", "10m", "30m"]}
INT_RANGES = {"nodes.disk_gb": (20, 2000), "nodes.min": (1, 100), "nodes.max": (1, 200),
              "alerts.nodes_not_ready": (0, 50), "alerts.drop_rate": (0, 100000),
              "alerts.error_ratio_pct": (1, 100), "alerts.cert_days": (1, 90)}


class BadChange(ValueError):
    pass


def parse_value(key: str, value):
    if key in INT_RANGES:
        low, high = INT_RANGES[key]
        try:
            number = int(str(value).strip())
        except ValueError:
            raise BadChange(f"{key} needs a whole number") from None
        if not low <= number <= high:
            raise BadChange(f"{key} must be between {low} and {high}")
        return number
    if key == "obs.scrape":
        jobs = value if isinstance(value, list) else [j.strip() for j in str(value).split(",") if j.strip()]
        unknown = [j for j in jobs if j not in SCRAPE]
        if unknown:
            raise BadChange(f"unknown scrape job: {', '.join(map(str, unknown))}")
        return [j for j in SCRAPE if j in jobs]
    if key == "kubernetes.version":
        text = str(value).strip()
        if text not in {"1.29", "1.30", "1.31", "1.32", "1.33"}:
            raise BadChange("kubernetes.version must be 1.29 to 1.33")
        return text
    if key in CHOICES:
        if value not in CHOICES[key]:
            raise BadChange(f"{key} must be one of {', '.join(CHOICES[key])}")
        return value
    raise BadChange(f"unknown key: {key}")


def layer_choices() -> list[str]:
    fleet = clusters()
    out = ["global", "cloud:gcp", "cloud:aws"] + [f"environment:{e}" for e in ENVS]
    out += [f"region:{r}" for r in sorted({c["region"] for c in fleet})]
    return out + [f"cluster:{c['name']}" for c in fleet]


def apply_change(layers: dict, layer: str, key: str, value) -> dict:
    if layer not in layer_choices():
        raise BadChange(f"unknown layer: {layer}")
    after = copy.deepcopy(layers)
    after.setdefault(layer, {})[key] = parse_value(key, value)
    return after


def _minor(version: str) -> int:
    return int(version.split(".")[1])


def findings(c: dict, before: dict, after: dict, changed: list[str]) -> list[dict]:
    """Blocks come only from what this change alters; older problems are reported by the fleet view."""
    out = []
    old, new = ({k: v for k, (v, _) in e.items()} for e in (before, after))
    prod = c["env"] == "prod"
    if "obs.scrape" in changed:
        for component, (job, _, alert, _, _) in COMPONENTS.items():
            if job in old["obs.scrape"] and job not in new["obs.scrape"]:
                out.append({"level": "block",
                            "text": f"{alert} would go blind: {component} metrics ({job}) are no longer scraped"})
    if {"nodes.min", "nodes.max"} & set(changed) and new["nodes.min"] > new["nodes.max"]:
        out.append({"level": "block", "text": f"nodes.min {new['nodes.min']} is above nodes.max {new['nodes.max']}"})
    if "kubernetes.version" in changed:
        step = _minor(new["kubernetes.version"]) - _minor(old["kubernetes.version"])
        if step < 0:
            out.append({"level": "block", "text": "control planes cannot be downgraded"})
        elif step > 1:
            out.append({"level": "block",
                        "text": f"{old['kubernetes.version']} to {new['kubernetes.version']} skips a minor version"})
    if prod and "network.policy" in changed and new["network.policy"] != "default-deny":
        out.append({"level": "block", "text": "prod must keep network policy default-deny"})
    if REPLACE_KEYS & set(changed):
        out.append({"level": "warn", "text": "node pool is replaced: nodes drain and are recreated"})
    if prod and "nodes.min" in changed and new["nodes.min"] < 3:
        out.append({"level": "block", "text": "prod needs at least 3 nodes to span zones"})
    return out


def stack_plan(c: dict, layers: dict, after_layers: dict, layer: str, key: str) -> dict:
    before, after = effective(layers, c), effective(after_layers, c)
    changed = sorted(k for k in after if before.get(k, (None,))[0] != after[k][0])
    in_scope = key in after_layers.get(layer, {}) and layer in layer_names(c)
    shadowed_by = after[key][1] if in_scope and after[key][1] != layer else None
    if not changed:
        action = "overridden" if shadowed_by else "no change"
    elif REPLACE_KEYS & set(changed):
        action = "replace node pool"
    elif all(k.startswith(("obs.", "alerts.")) for k in changed):
        action = "monitoring only"
    else:
        action = "update in place"
    found = findings(c, before, after, changed) if changed else []
    if not changed:
        gate = "skipped"
    elif any(f["level"] == "block" for f in found):
        gate = "blocked"
    elif c["env"] == "prod":
        gate = "needs approval"
    else:
        gate = "auto apply"
    return {**c, "action": action, "gate": gate, "findings": found,
            "changes": [{"key": k, "from": before[k][0], "to": after[k][0]} for k in changed],
            "kept": {"layer": shadowed_by, "value": after[key][0]} if shadowed_by else None}




def plan(layers: dict, layer: str, key: str, value) -> dict:
    after = apply_change(layers, layer, key, value)
    stacks = [stack_plan(c, layers, after, layer, key) for c in clusters()]
    touched = [s for s in stacks if s["changes"]]
    summary = {
        "stacks": len(stacks),
        "touched": len(touched),
        "replaced": sum(s["action"] == "replace node pool" for s in touched),
        "blocked": sum(s["gate"] == "blocked" for s in touched),
        "overridden": sum(s["kept"] is not None for s in stacks),
    }
    return {"layer": layer, "key": key, "value": after[layer][key], "summary": summary, "stacks": stacks}
