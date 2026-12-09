"""Waves, holds and the health gate. Nothing in here asks a model."""
from adoptdesk.fleet import CHANGES, CLUSTERS, TIERS

ERROR_LIMIT = 0.01
WAVES = ["canary: one dev cluster per cloud", "rest of dev, all staging", "production", "tier 0", "after the freeze"]
HOLDING = {"needs-help": "team asked for help", "objection": "team objects; needs a decision", "unclear": "reply is unclear; follow up"}


def _wave(cluster, canaries):
    if cluster["name"] in canaries:
        return 0
    return max(1, TIERS.index(cluster["tier"]))


def build(change_id: str, tags: dict[str, str] | None = None) -> dict:
    change, tags = CHANGES[change_id], tags or {}
    canaries, clouds = set(), set()
    for c in CLUSTERS:
        if c["tier"] == "dev" and c["cloud"] not in clouds and not change["blocker"](c) and tags.get(c["team"], "ready") == "ready":
            canaries.add(c["name"])
            clouds.add(c["cloud"])
    waves = [{"name": n, "clusters": []} for n in WAVES]
    held, conflicts = [], []
    for c in CLUSTERS:
        blocker, tag = change["blocker"](c), tags.get(c["team"], "")
        row = {"name": c["name"], "cloud": c["cloud"], "team": c["team"], "tier": c["tier"]}
        if blocker:
            held.append({**row, "reason": blocker, "source": "scan"})
            if tag == "ready":
                conflicts.append(f"{c['team']} replied ready, but {c['name']}: {blocker}")
        elif tag in HOLDING:
            held.append({**row, "reason": HOLDING[tag], "source": "reply"})
        else:
            waves[4 if tag == "freeze" else _wave(c, canaries)]["clusters"].append(row)
    scheduled = sum(len(w["clusters"]) for w in waves)
    return {"change": change_id, "title": change["title"], "waves": waves, "held": held, "conflicts": conflicts,
            "total": len(CLUSTERS), "scheduled": scheduled, "frozen": len(waves[4]["clusters"])}


def run(change_id: str, tags: dict[str, str] | None, upto: int) -> dict:
    """Apply waves 0..upto. The first cluster over the error limit halts everything after its wave."""
    change, plan = CHANGES[change_id], build(change_id, tags)
    halted, adopted = None, 0
    for i, wave in enumerate(plan["waves"]):
        if halted:
            wave["status"] = "held by the gate"
        elif i > upto:
            wave["status"] = "not started"
        else:
            bad = [c for c in wave["clusters"] if change["bad"].get(c["name"], 0) > ERROR_LIMIT]
            if bad:
                name = bad[0]["name"]
                halted = {"wave": i, "cluster": name, "error_ratio": change["bad"][name], "limit": ERROR_LIMIT,
                          "cause": change["why"], "action": f"roll back {name}, fix, rerun this wave"}
                wave["status"] = "halted"
                adopted += len(wave["clusters"]) - len(bad)
            else:
                wave["status"] = "healthy" if wave["clusters"] else "empty"
                adopted += len(wave["clusters"])
    return {**plan, "halted": halted, "adopted": adopted}
