from __future__ import annotations

from .model import COMPONENTS, PLANS, SAMPLES, get_cluster, vkey


def services_on(cluster: str, services: list[dict] | None = None) -> list[dict]:
    pool = services or [{"name": k, **v} for k, v in SAMPLES.items()]
    return [s for s in pool if s["cluster"] == cluster]


def plan(cluster: str, target: str, services: list[dict] | None = None) -> dict:
    cl = get_cluster(cluster)
    cur, tgt = vkey(cl["k8s"]), vkey(target)
    blocks = []
    if tgt <= cur:
        blocks.append(f"{target} is not newer than {cl['k8s']}")
    elif tgt[1] - cur[1] > 1:
        blocks.append(f"skipping a minor version ({cl['k8s']} to {target}); upgrade one minor at a time")
    for s in services_on(cluster, services):
        c = COMPONENTS[s["component"]]
        if vkey(target) > vkey(c["k8s"][1]):
            blocks.append(f"{s['name']}: {c['operator']} supports Kubernetes up to {c['k8s'][1]}; upgrade the operator first")
        if s["replicas"] < 2:
            blocks.append(f"{s['name']}: single replica would be down while its node drains")
    def load(pool):
        return sum(PLANS[s["plan"]][0] * s["replicas"] for s in pool)

    baseline = [{"name": k, **v} for k, v in SAMPLES.items() if v["cluster"] == cluster]
    spare_cpu = cl["nodes"] * cl["node_cpu"] - cl["used_cpu"] - load(services_on(cluster, services)) + load(baseline)
    if spare_cpu < cl["node_cpu"]:
        blocks.append(f"only {spare_cpu} CPU spare; one node ({cl['node_cpu']} CPU) cannot be drained safely")
    waves, left, i = [], cl["nodes"], 1
    while left > 0:
        k = min(cl["pool_size"], left)
        waves.append({"wave": i, "nodes": k})
        left -= k
        i += 1
    steps = [f"control plane {cl['k8s']} -> {target}"]
    for w in waves:
        steps += [f"wave {w['wave']}: cordon and drain {w['nodes']} node(s), respecting PDBs",
                  f"wave {w['wave']}: replace {w['nodes']} node(s) at {target}, wait for ready"]
    steps.append("verify every managed service reports healthy replicas")
    return {"cluster": cluster, "from": cl["k8s"], "to": target, "blocked": bool(blocks), "blocks": blocks,
            "waves": waves, "steps": [] if blocks else steps, "services": [s["name"] for s in services_on(cluster, services)]}


def next_minor(cluster: str) -> str:
    cl = get_cluster(cluster)
    a, b = cl["k8s"].split(".")
    return f"{a}.{int(b) + 1}"

