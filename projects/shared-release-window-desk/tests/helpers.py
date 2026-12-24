"""Small workspaces for cases worked out by hand."""

import copy
import json

from windowdesk.sample import load
from windowdesk.world import World


def sample():
    return copy.deepcopy(load())


def change(ws, cid):
    return next(c for c in ws["changes"] if c["id"] == cid)


def edit(ws, cid, old, new):
    art = change(ws, cid)["artefacts"][0]
    assert old in art["text"]
    art["text"] = art["text"].replace(old, new)


def node(name, pool="apps", cpu="4", version="v1.31.0"):
    return f"""apiVersion: v1
kind: Node
metadata: {{name: {name}, labels: {{agentpool: {pool}}}}}
status: {{allocatable: {{cpu: "{cpu}", memory: 16Gi}}, nodeInfo: {{kubeletVersion: {version}}}}}
"""


def deployment(name, replicas=2, cpu="100m", env="", image="1", extra="", columns=""):
    note = f"  annotations: {{release-window/db-columns: \"{columns}\"}}\n" if columns else ""
    return f"""apiVersion: apps/v1
kind: Deployment
metadata:
  name: {name}
{note}spec:
  replicas: {replicas}
  template:
    metadata: {{labels: {{app: {name}}}}}
    spec:
{extra}      containers:
        - name: main
          image: registry.example.internal/{name}:{image}
          resources: {{requests: {{cpu: {cpu}, memory: 100Mi}}}}
          env: [{{name: TARGET, value: "{env}"}}]
"""


def pdb(name, spec, api="policy/v1"):
    return f"""apiVersion: {api}
kind: PodDisruptionBudget
metadata: {{name: {name}}}
spec:
  {spec}
  selector: {{matchLabels: {{app: {name}}}}}
"""


def docs(*parts):
    return "---\n".join(parts)


def rc(address, before, after, actions=("update",), unknown=None):
    kind, name = address.split(".")
    return {"address": address, "mode": "managed", "type": kind, "name": name,
            "change": {"actions": list(actions), "before": before, "after": after, "after_unknown": unknown or {}}}


def plan(*rcs):
    return json.dumps({"format_version": "1.2", "resource_changes": list(rcs)}, indent=1)


def upgrade(before="1.31", after="1.32", pool=True):
    out = [rc("azurerm_kubernetes_cluster.k", {"name": "k", "kubernetes_version": before},
              {"name": "k", "kubernetes_version": after})]
    if pool:
        ref = {"name": "apps", "kubernetes_cluster_id": "/x/managedClusters/k", "node_count": 1}
        out.append(rc("azurerm_kubernetes_cluster_node_pool.apps", {**ref, "orchestrator_version": before},
                      {**ref, "orchestrator_version": after}))
    return plan(*out)


def chg(cid, text, **kw):
    base = {"id": cid, "title": cid, "team": "T", "pipeline": "Jenkins", "run": "", "cluster": "k",
            "priority": "should", "minutes": 10, "undo_minutes": 5, "state": "",
            "artefacts": [{"name": f"{cid}.txt", "text": text}]}
    return {**base, **kw}


def ws(live, *changes, version="1.31", minutes=600, engineers=2, keep=True, clouds=None):
    clusters = [{"name": "k", "cloud": "Azure", "version": version, "live": live}]
    for name, text in (clouds or {}).items():
        clusters.append({"name": name, "cloud": "AWS", "version": version, "live": text})
    return {"window": {"start": "22:00", "minutes": minutes, "engineers": engineers, "keep_way_back": keep},
            "clusters": clusters, "changes": list(changes)}


def breaks(space, applied, cid):
    world = World(space)
    return [f.rule for f in world.check(world.mask(applied), world.index[cid]) if f.level == "break"]
