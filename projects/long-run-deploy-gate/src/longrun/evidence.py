"""Puts the recorded answers of a real Nomad server next to the answers of this project."""

import json
from functools import cache
from importlib.resources import files

from . import jobspec


def ours(before_text: str, after_text: str) -> dict:
    """The same numbers `nomad job plan` gives for a job with every worker running on one node in "shop"."""
    before, after = jobspec.parse(before_text, "running"), jobspec.parse(after_text, "merged")
    changes = jobspec.compare(before, after)
    result = {}
    for name in sorted(before.groups.keys() | after.groups.keys()):
        old, new = before.groups.get(name), after.groups.get(name)
        row = result[name] = dict.fromkeys(("ignore", "in_place", "destroy", "place", "stop", "canary"), 0)
        if new is None or old is None:
            row["stop" if new is None else "place"] = (old or new).count
            continue
        mine = [c for c in changes if c.group in (None, name)]
        left = min(old.count, new.count)
        row["stop"], row["place"] = max(0, old.count - new.count), max(0, new.count - old.count)
        moved = "shop" not in after.datacenters or any(
            rule.get("attribute") == "${meta.site}" and rule.get("value") != "onprem" for rule in new.constraints)
        if moved or any(c.effect == "replace" for c in mine):
            canary = int(new.update.get("canary", 0))
            # Nomad's plan shows only the first step of a rolling update. The rest is listed as ignored.
            first = 0 if canary else min(left, int(new.update.get("max_parallel", 1)))
            row["destroy"], row["ignore"], row["canary"] = first, left - first, canary
        elif mine:
            row["in_place"] = left
        else:
            row["ignore"] = left
    return result


@cache
def table() -> dict:
    record = json.loads((files("longrun") / "nomad_record.json").read_text())
    rows = []
    for case in record["plans"]:
        answer = ours(record["before"], case["after"])
        rows.append({"title": case["title"], "nomad": case["nomad"], "ours": answer, "same": answer == case["nomad"]})
    return {"nomad": record["nomad"], "plans": rows, "stops": record["stops"]}
