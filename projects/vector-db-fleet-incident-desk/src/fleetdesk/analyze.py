"""Deterministic core: alert correlation, log-template mining, root component, blast radius, SLO burn,
gated runbook proposals, RCA draft. The model never decides any of this; it only narrates it.
"""
import math
import re

from fleetdesk.actions import NEEDS_SECOND
from fleetdesk.redact import redact
from fleetdesk.scenarios import CAUSES, CLUSTER, DEPS, FLEET, PLATFORM, Storm, clock

WINDOW_MIN = 10
CHANGE_WINDOW_MIN = 60
PAGE_FAST, PAGE_SLOW = 14.4, 6.0
SLO_TARGET = 0.999
SIGNALS = {
    "objectstore_throttle": re.compile(r"SlowDown|Please reduce your request rate|GetObject throttled"),
    "etcd_space": re.compile(r"database space exceeded|etcdserver: request timed out|apply request took too long"),
    "mq_backlog": re.compile(r"backlog quota exceeded|consumer lag"),
    "querynode_oom": re.compile(r"OOMKilled|insufficient memory to load segment"),
    "indexnode_starved": re.compile(r"FailedScheduling|max node group size|no indexnode available"),
    "bad_rollout": re.compile(r"Readiness probe failed|incompatible meta schema|CrashLoopBackOff"),
}
CHANGE_KIND = {"bad_rollout": re.compile(r"helm upgrade"), "indexnode_starved": re.compile(r"node_pool\.max_size")}
LABEL = {
    "objectstore_throttle": "Object-store request throttling (regional, provider side)",
    "etcd_space": "etcd database space exceeded (NOSPACE alarm)",
    "mq_backlog": "Message-queue backlog blocking producers",
    "querynode_oom": "Query nodes killed for memory while loading segments",
    "indexnode_starved": "Index builds starved after a node-pool capacity cut",
    "bad_rollout": "Bad Helm rollout wave (incompatible meta schema)",
    "undetermined": "Undetermined: the evidence supports two or no causes equally",
    "benign": "Flapping warning with no known failure signature",
}
SHARED_KEY = {
    "objectstore_throttle": lambda g: (CLUSTER[g["cluster"]].cloud, CLUSTER[g["cluster"]].region),
    "bad_rollout": lambda g: g["release"],
}
MASK = re.compile(r"\b[\w.-]*\d[\w.-]*\b")
KNOWN_BENIGN = re.compile(r"^(compaction finished|gc: dropped|heartbeat ok|flush finished|slow query)")


def closure(comp: str) -> set[str]:
    seen, stack = set(), [comp]
    while stack:
        for d in DEPS.get(stack.pop(), ()):
            if d not in seen:
                seen.add(d)
                stack.append(d)
    return seen


def prepare(storm: Storm) -> tuple[list[dict], dict[str, int]]:
    logs, total = [], {}
    for lg in storm.logs:
        text, counts = redact(lg.text)
        for k, v in counts.items():
            total[k] = total.get(k, 0) + v
        logs.append({"t": lg.t, "cluster": lg.cluster, "component": lg.component, "text": text})
    return logs, total


def mine_templates(logs: list[dict]) -> list[dict]:
    tmpl: dict[str, dict] = {}
    for lg in logs:
        key = MASK.sub("<*>", lg["text"])
        e = tmpl.setdefault(key, {"template": key, "count": 0, "clusters": set(), "example": lg["text"]})
        e["count"] += 1
        e["clusters"].add(lg["cluster"])
    rows = sorted(tmpl.values(), key=lambda e: (KNOWN_BENIGN.match(e["template"]) is not None, -e["count"], e["template"]))
    return [{"id": f"t{i + 1}", "template": e["template"], "count": e["count"], "clusters": len(e["clusters"]),
             "example": e["example"], "novel": KNOWN_BENIGN.match(e["template"]) is None} for i, e in enumerate(rows)]


def classify(texts: list[str]) -> tuple[str, dict[str, int]]:
    score = {c: sum(1 for t in texts if rx.search(t)) for c, rx in SIGNALS.items()}
    score = {c: n for c, n in score.items() if n}
    if not score:
        return "undetermined", {}
    ranked = sorted(score.items(), key=lambda kv: (-kv[1], kv[0]))
    if len(ranked) > 1 and ranked[0][1] == ranked[1][1]:
        return "undetermined", score
    return ranked[0][0], score


def _local_groups(storm: Storm, logs: list[dict]) -> list[dict]:
    by_cluster: dict[str, list] = {}
    for a in storm.alerts:
        by_cluster.setdefault(a.cluster, []).append(a)
    groups = []
    for alerts in by_cluster.values():
        cur = [alerts[0]]
        for a in alerts[1:]:
            if a.t - cur[-1].t <= WINDOW_MIN:
                cur.append(a)
            else:
                groups.append(cur)
                cur = [a]
        groups.append(cur)
    out = []
    for al in groups:
        t0, t1 = al[0].t, al[-1].t
        lg = [x for x in logs if x["cluster"] == al[0].cluster and t0 - 5 <= x["t"] <= t1 + 8]
        cause, score = classify([x["text"] for x in lg])
        release = next((a.release for a in al if a.release), "")
        out.append({"cluster": al[0].cluster, "alerts": al, "logs": lg, "cause": cause, "score": score,
                    "t0": t0, "t1": t1, "release": release})
    return sorted(out, key=lambda g: (g["t0"], g["cluster"]))


def _merge(groups: list[dict]) -> list[list[dict]]:
    parent = list(range(len(groups)))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for i, gi in enumerate(groups):
        for j in range(i + 1, len(groups)):
            gj = groups[j]
            key = SHARED_KEY.get(gi["cause"])
            if key and gi["cause"] == gj["cause"] and key(gi) == key(gj) and abs(gi["t0"] - gj["t0"]) <= WINDOW_MIN:
                parent[find(j)] = find(i)
    merged: dict[int, list] = {}
    for i, g in enumerate(groups):
        merged.setdefault(find(i), []).append(g)
    return sorted(merged.values(), key=lambda m: (min(g["t0"] for g in m), m[0]["cluster"]))


def frontier(alerts) -> list[str]:
    comps = {a.component for a in alerts}
    return sorted(c for c in comps if not (closure(c) & comps))


def slo(clusters: list[str], err: dict, span_min: int) -> dict:
    ten = [CLUSTER[c].tenants for c in clusters]
    tot = math.fsum(ten)
    ratio = {w: math.fsum(err[c][w] * CLUSTER[c].tenants for c in clusters) / tot for w in ("5m", "30m", "1h", "6h")}
    budget = 1 - SLO_TARGET
    burn = {w: round(r / budget, 1) for w, r in ratio.items()}
    if (burn["1h"] >= PAGE_FAST and burn["5m"] >= PAGE_FAST) or (burn["6h"] >= PAGE_SLOW and burn["30m"] >= PAGE_SLOW):
        sev = "page"
    elif burn["1h"] >= 3 and burn["5m"] >= 3:
        sev = "ticket"
    else:
        sev = "none"
    return {"target": SLO_TARGET, "burn": burn, "severity": sev,
            "budget_consumed_pct": round(burn["5m"] * span_min / (30 * 24 * 60) * 100, 2),
            "rule": "page if burn >= 14.4 on 1h and 5m, or >= 6 on 6h and 30m; ticket if >= 3 on 1h and 5m"}


def blast(clusters: list[str]) -> dict:
    ft, fn = math.fsum(c.tenants for c in FLEET), math.fsum(c.nodes for c in FLEET)
    ten = int(math.fsum(CLUSTER[c].tenants for c in clusters))
    nodes = int(math.fsum(CLUSTER[c].nodes for c in clusters))
    return {"clusters": len(clusters), "tenants": ten, "nodes": nodes, "fleet_clusters": len(FLEET),
            "fleet_tenants": int(ft), "tenant_pct": round(ten / ft * 100, 1), "node_pct": round(nodes / fn * 100, 1),
            "clouds": sorted({CLUSTER[c].cloud for c in clusters}),
            "regions": sorted({f"{CLUSTER[c].cloud}/{CLUSTER[c].region}" for c in clusters})}


def correlate_changes(storm: Storm, cause: str, clusters: list[str], t0: int) -> dict:
    rx = CHANGE_KIND.get(cause)
    cands = []
    for c in storm.changes:
        in_win = -CHANGE_WINDOW_MIN <= c.t - t0 <= 0
        same = c.cluster in clusters
        kind = bool(rx and rx.search(c.text))
        cands.append({"id": c.id, "t": c.t, "clock": clock(c.t), "cluster": c.cluster, "text": c.text,
                      "in_window": in_win, "same_scope": same, "kind_match": kind, "implicated": in_win and same and kind})
    imp = [c["id"] for c in cands if c["implicated"]]
    return {"culprits": imp, "candidates": [c for c in cands if c["same_scope"] or c["in_window"]]}


def correlate(storm: Storm) -> dict:
    logs, redactions = prepare(storm)
    locals_ = _local_groups(storm, logs)
    incidents = []
    for n, m in enumerate(_merge(locals_)):
        alerts = sorted((a for g in m for a in g["alerts"]), key=lambda a: (a.t, a.id))
        clusters = sorted({g["cluster"] for g in m})
        cause = m[0]["cause"]
        suppressed = len(alerts) == 1 and alerts[0].severity == "warning" and cause == "undetermined"
        if suppressed:
            cause = "benign"
        t0, t1 = alerts[0].t, alerts[-1].t
        incidents.append({"key": f"inc-{n + 1}", "cause": cause, "cause_label": LABEL[cause], "suppressed": suppressed,
                          "clusters": clusters, "alerts": [a.id for a in alerts], "t0": t0, "t1": t1,
                          "span_min": t1 - t0 + WINDOW_MIN, "naive_groups": len(m),
                          "logs": [x for g in m for x in g["logs"]],
                          "frontier": frontier(alerts), "release": m[0]["release"]})
    return {"incidents": incidents, "logs": logs, "redactions": redactions}


def root_of(cause: str, fr: list[str]) -> dict:
    if cause in ("undetermined", "benign"):
        return {"root": None, "consistent": False, "note": "no root component is named"}
    root = CAUSES[cause][0]
    reach = set(fr).union(*(closure(f) for f in fr)) | set(PLATFORM)
    return {"root": root, "consistent": root in reach,
            "note": (f"{root} is itself firing" if root in fr else
                     f"{root} is a shared dependency of the firing components ({', '.join(fr)})" if root in reach
                     else f"{root} is NOT reachable from the firing components ({', '.join(fr)})")}


def detail(storm: Storm, inc: dict, redactions_all: dict) -> dict:
    texts = [x["text"] for x in inc["logs"]]
    tmpl = mine_templates(inc["logs"])
    alerts = [a for a in storm.alerts if a.id in set(inc["alerts"])]
    ch = correlate_changes(storm, inc["cause"], inc["clusters"], inc["t0"])
    rt = root_of(inc["cause"], inc["frontier"])
    span = inc["span_min"]
    return {"incident": {k: v for k, v in inc.items() if k != "logs"}, "root": rt, "templates": tmpl,
            "alerts": [{"id": a.id, "clock": clock(a.t), "cluster": a.cluster, "component": a.component, "name": a.name,
                        "severity": a.severity} for a in alerts],
            "changes": ch, "blast": blast(inc["clusters"]), "slo": slo(inc["clusters"], storm.err, span),
            "log_lines": len(texts)}


COMPONENT_NS = "milvus"


def proposals(cause: str, clusters: list[str], culprits: list[str], storm: Storm, release: str) -> list[dict]:
    c = clusters[0]
    k = f"kubectl --context {c} -n {COMPONENT_NS}"
    more = f"; repeat on the other {len(clusters) - 1} cluster(s) once this one is confirmed" if len(clusters) > 1 else ""
    ver = release.split("-", 1)[-1] if release else ""
    table = {
        "objectstore_throttle": [
            (f"{k} logs deploy/milvus-datanode --tail=50", f"Confirm the 503 SlowDown responses on {c}{more}"),
            (f"{k} get pods -l app.kubernetes.io/component=indexnode", "Check whether index builds are retrying in a storm"),
            (None, "Reviewed Helm change: lower datanode flush and indexnode upload concurrency to cut request rate (no command: needs a PR)"),
        ],
        "etcd_space": [
            ("etcdctl --endpoints=milvus-etcd.milvus:2379 endpoint status -w table", f"Read DB size and leader on {c}"),
            ("etcdctl --endpoints=milvus-etcd.milvus:2379 defrag", "Defragment after compaction (needs a second approver)"),
            ("etcdctl --endpoints=milvus-etcd.milvus:2379 alarm disarm", "Clear the NOSPACE alarm once space is free (needs a second approver)"),
        ],
        "mq_backlog": [
            (f"{k} get pods -l app.kubernetes.io/name=pulsar", "Inspect broker and bookie health"),
            (f"{k} scale statefulset/milvus-pulsar-bookie --replicas=5", "Add bookie capacity (needs a second approver)"),
            (f"{k} logs deploy/milvus-datanode --tail=50", "Confirm consumers resume after capacity is added"),
        ],
        "querynode_oom": [
            (f"{k} describe pod -l app.kubernetes.io/component=querynode", "Read last state and memory limit"),
            (f"{k} scale deploy/milvus-querynode --replicas=6", "Spread segments over more nodes (needs a second approver)"),
            (None, "Move the largest collection to a dedicated tier or release unused partitions (needs the owner)"),
        ],
        "indexnode_starved": [
            (f"{k} get pods --field-selector=status.phase=Pending", "Confirm indexnode pods are Pending"),
            ("terraform plan -var node_pool.max_size=previous -target=module.nodes", "Preview restoring the node-pool ceiling"),
            ("terraform apply -var node_pool.max_size=previous -target=module.nodes", "Apply it (needs a second approver)"),
        ],
        "bad_rollout": [
            (f"helm --kube-context {c} -n {COMPONENT_NS} history milvus", f"Find the previous good revision{more}"),
            (f"helm --kube-context {c} -n {COMPONENT_NS} rollback milvus", f"Roll back {ver or 'the release'} on the first cluster of the wave"),
            (f"argocd app diff milvus-{c}", "Pause the next wave: pin the app to the previous chart in Git"),
        ],
        "undetermined": [(f"{k} get events --sort-by=.lastTimestamp", "Collect more evidence; no action justified yet")],
        "benign": [(f"{k} get events --sort-by=.lastTimestamp", "Nothing to do; keep the alert as a ticket")],
    }[cause]
    return [{"command": cmd, "why": why, "source": "runbook" if cmd else "manual",
             "second_approver": bool(cmd and NEEDS_SECOND.match(cmd))} for cmd, why in table]


PREVENT = {
    "objectstore_throttle": "Key-prefix sharding and request-rate budgets per cluster; alert on 503 ratio before flush errors; stagger index uploads across clusters in a region.",
    "etcd_space": "Alert at 60% of the etcd quota; schedule compaction and defrag; cap per-tenant collection counts that inflate metadata.",
    "mq_backlog": "Alert on backlog age, not only size; autoscale bookies on backlog; set per-tenant produce quotas.",
    "querynode_oom": "Admission check: refuse a segment load that does not fit the node's memory with headroom; per-collection memory budgets.",
    "indexnode_starved": "Require plan review when node_pool.max_size drops below indexnode demand; add a Pending-pods alert.",
    "bad_rollout": "Canary one low-tenant cluster per wave with an automatic rollback on readiness failure; gate on a meta-schema compatibility check.",
}


def postmortem(storm: Storm, inc: dict, d: dict) -> str:
    if inc["suppressed"]:
        return (f"# Review: flapping warning on {inc['clusters'][0]}\n\nNo postmortem. One warning, no failure signature, "
                f"burn {d['slo']['burn']['1h']}x on 1h, below the paging rule. Action: keep it as a ticket and add "
                f"hysteresis to the CompactionSlow alert.\n")
    if inc["cause"] == "undetermined":
        return (f"# Review: {', '.join(inc['clusters'])}\n\nNo postmortem. Two failure signatures matched equally, so no cause "
                f"is named. Action: a person reads the logs; do not run a runbook until the signal is resolved.\n")
    b, s = d["blast"], d["slo"]
    lines = [f"# Postmortem draft: {LABEL[inc['cause']]}", "",
             f"**Impact:** {b['tenants']} of {b['fleet_tenants']} tenants ({b['tenant_pct']}%) on {b['clusters']} cluster(s) "
             f"({', '.join(b['regions'])}); {s['budget_consumed_pct']}% of the 30-day error budget over {inc['span_min']} min "
             f"(burn {s['burn']['5m']}x at peak). Severity by rule: {s['severity']}.",
             f"**Root component:** {d['root']['root']} ({d['root']['note']}).",
             f"**Firing frontier:** {', '.join(inc['frontier'])}."]
    cu = d["changes"]["culprits"]
    byid = {c["id"]: c for c in d["changes"]["candidates"]}
    lines.append("**Trigger:** " + (f"{byid[cu[0]]['text']} ([{cu[0]}]" + (f" and {len(cu) - 1} more)" if len(cu) > 1 else ")")
                                    if cu else "no deploy or infrastructure change in the window; the cause is load or provider side."))
    lines += ["", f"**Prevention:** {PREVENT[inc['cause']]}", "",
              "_Draft generated from computed evidence; the on-call owner edits and signs it._"]
    return "\n".join(lines)
