"""Simulated customer clusters.

Each scenario is a small spec (what the customer's cluster is configured to do)
plus a pure function that renders that spec into the same artefacts an on-call
engineer reads: pods, events, logs, helm history and a few cloud readouts.
Fixes mutate the spec and the cluster is rendered again, so a fix that does not
address the cause leaves the evidence unchanged.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Snapshot:
    ns: str
    app: str
    release: str
    pods: list[dict]
    events: list[dict]
    logs: dict[str, list[str]]
    helm: list[dict]
    extra: dict = field(default_factory=dict)
    health: dict = field(default_factory=lambda: {"ok": False, "summary": ""})
    sections: list[dict] = field(default_factory=list)


def pod(app, suffix, ready, status, restarts, age, node, reason=None, exit_code=None,
        cpu="14m", mem="92Mi", ip="10.0.1.21"):
    return {
        "name": f"{app}-{suffix}", "ready": ready, "status": status, "restarts": restarts,
        "age": age, "node": node, "reason": reason, "exit_code": exit_code,
        "cpu": cpu, "mem": mem, "ip": ip,
    }


def ev(age, kind, reason, obj, msg):
    return {"age": age, "type": kind, "reason": reason, "obj": obj, "msg": msg}


def hrow(rev, updated, status, chart, app_ver, desc):
    return {"rev": rev, "updated": updated, "status": status, "chart": chart,
            "app": app_ver, "desc": desc}


def _table(head, rows):
    cols = [head] + rows
    widths = [max(len(str(r[i])) for r in cols) for i in range(len(head))]
    return ["   ".join(str(c).ljust(widths[i]) for i, c in enumerate(r)).rstrip() for r in cols]


def render_sections(sp, s: Snapshot) -> list[dict]:
    ns, app = s.ns, s.app
    sec = []

    def add(sid, title, cmd, lines, keys=None):
        sec.append({"id": sid, "title": title, "cmd": cmd, "lines": lines,
                    "keys": [k.lower() for k in (keys or [cmd.replace(f" -n {ns}", "")])]})

    add("pods", "Pods", f"kubectl get pods -n {ns}",
        _table(["NAME", "READY", "STATUS", "RESTARTS", "AGE"],
               [[p["name"], p["ready"], p["status"], p["restarts"], p["age"]] for p in s.pods]),
        ["kubectl get pods", "kubectl get pod", "kubectl get po", "kubectl get pods -o wide"])
    add("events", "Events", f"kubectl get events -n {ns} --sort-by=.lastTimestamp",
        _table(["LAST SEEN", "TYPE", "REASON", "OBJECT", "MESSAGE"],
               [[e["age"], e["type"], e["reason"], e["obj"], e["msg"]] for e in s.events]),
        ["kubectl get events --sort-by=.lastTimestamp", "kubectl get events"])
    bad = next((p for p in s.pods if p["status"] != "Running" or p["reason"]), s.pods[0] if s.pods else None)
    if bad:
        d = [f"Name:         {bad['name']}", f"Namespace:    {ns}", f"Node:         {bad['node']}",
             f"Status:       {'Running' if bad['status'] in ('Running', 'CrashLoopBackOff') else bad['status']}",
             f"IP:           {bad['ip']}", "Containers:", f"  {app}:",
             f"    Image:          {sp.get('image', app)}:{sp.get('tag', 'latest')}",
             f"    Port:           {sp.get('app_port', 8080)}/TCP"]
        if bad["reason"]:
            d += ["    State:          Waiting (CrashLoopBackOff)" if "Crash" in bad["status"] else f"    State:          {bad['status']}",
                  "    Last State:     Terminated",
                  f"      Reason:       {bad['reason']}", f"      Exit Code:    {bad['exit_code']}"]
        else:
            d += [f"    State:          {bad['status']}"]
        d += [f"    Ready:          {'True' if bad['ready'].split('/')[0] == bad['ready'].split('/')[1] else 'False'}",
              f"    Restart Count:  {bad['restarts']}"]
        if sp.get("mem_lim_mi"):
            d += [f"    Limits:         memory: {sp['mem_lim_mi']}Mi",
                  f"    Requests:       cpu: {sp.get('cpu_req_m', 100)}m, memory: {sp.get('mem_req_mi', 128)}Mi"]
        if sp.get("probe_port"):
            d += [f"    Readiness:      http-get http://:{sp['probe_port']}{sp.get('probe_path', '/healthz')} "
                  f"delay={sp.get('probe_delay', 5)}s timeout=1s period=10s #failure=3"]
        d += ["Events:"] + ["  " + ln for ln in _table(
            ["Type", "Reason", "Age", "Message"],
            [[e["type"], e["reason"], e["age"], e["msg"]] for e in s.events if bad["name"] in e["obj"]][:5])]
        add("describe", f"Describe {bad['name']}", f"kubectl describe pod {bad['name']} -n {ns}", d,
            [f"kubectl describe pod {bad['name']}"])
    for name, lines in s.logs.items():
        flag = " --previous" if sp.get("logs_previous") else ""
        add(f"logs:{name}", f"Logs {name}", f"kubectl logs {name}{flag} -n {ns}", lines,
            [f"kubectl logs {name}{flag}".strip(), f"kubectl logs {name}"])
    add("top", "Resource use", f"kubectl top pod -n {ns}",
        _table(["NAME", "CPU(cores)", "MEMORY(bytes)"], [[p["name"], p["cpu"], p["mem"]] for p in s.pods]),
        ["kubectl top pod", "kubectl top pods"])
    if s.helm:
        add("helm", "Helm history", f"helm history {s.release} -n {ns}",
            _table(["REVISION", "UPDATED", "STATUS", "CHART", "APP VERSION", "DESCRIPTION"],
                   [[h["rev"], h["updated"], h["status"], h["chart"], h["app"], h["desc"]] for h in s.helm]),
            [f"helm history {s.release}"])
    for x in s.extra.get("sections", []):
        add(x["id"], x["title"], x["cmd"], x["lines"], x.get("keys"))
    return sec


def healthy_row(app, n, node="node-a", cpu="22m", mem="118Mi"):
    sufx = ["6c7d9b5f4-2hq8x", "6c7d9b5f4-9vtk7", "6c7d9b5f4-m4n2c", "6c7d9b5f4-xw5jd"]
    return [pod(app, sufx[i], "1/1", "Running", 0, "3m", node, cpu=cpu, mem=mem, ip=f"10.0.1.{30 + i}")
            for i in range(n)]


def sim_env(sp) -> Snapshot:
    ns, app = sp["ns"], sp["app"]
    ok = "STRIPE_WEBHOOK_SECRET" in sp["env"]
    helm = [hrow(11, "Dec 17 16:02", "superseded", "porter-app-0.41.2", "3.8.0", "Upgrade complete"),
            hrow(12, "Dec 19 13:51", "deployed", "porter-app-0.41.2", "3.8.1", "Upgrade complete")]
    if ok:
        pods = healthy_row(app, 2, "ip-10-0-4-17.ec2.internal")
        sp["logs_previous"] = False
        logs = {pods[0]["name"]: [
            "2026-12-19T14:21:40Z INFO  checkout-api 3.8.1 starting (env=production)",
            "2026-12-19T14:21:41Z INFO  stripe webhook signing secret loaded",
            "2026-12-19T14:21:41Z INFO  listening on 0.0.0.0:8080"]}
        events = [ev("2m", "Normal", "Pulled", f"pod/{pods[0]['name']}", "Container image already present on machine"),
                  ev("2m", "Normal", "Started", f"pod/{pods[0]['name']}", f"Started container {app}")]
        health = {"ok": True, "summary": "2/2 pods Running and Ready, 0 restarts since the change"}
    else:
        r = sp.get("restarts_base", 9)
        age = "40s" if sp.get("restarted") else "27m"
        pods = [pod(app, "7d9f6b8c5-4xk2p", "0/1", "CrashLoopBackOff", r, age, "ip-10-0-4-17.ec2.internal", "Error", 1, "0m", "0Mi", "10.0.1.21"),
                pod(app, "7d9f6b8c5-m8qzv", "0/1", "CrashLoopBackOff", r + 2, age, "ip-10-0-5-3.ec2.internal", "Error", 1, "0m", "0Mi", "10.0.2.8")]
        sp["logs_previous"] = True
        logs = {pods[0]["name"]: [
            "2026-12-19T14:09:12Z INFO  checkout-api 3.8.1 starting (env=production)",
            "Traceback (most recent call last):",
            '  File "/app/main.py", line 14, in <module>',
            "    app = create_app()",
            '  File "/app/config.py", line 22, in load_settings',
            '    webhook_secret = os.environ["STRIPE_WEBHOOK_SECRET"]',
            "KeyError: 'STRIPE_WEBHOOK_SECRET'"]}
        events = [ev("27m", "Normal", "Scheduled", f"pod/{pods[0]['name']}", f"Successfully assigned {ns}/{pods[0]['name']} to {pods[0]['node']}"),
                  ev("26m", "Normal", "Pulled", f"pod/{pods[0]['name']}", "Container image already present on machine"),
                  ev("2m", "Warning", "BackOff", f"pod/{pods[0]['name']}", "Back-off restarting failed container")]
        health = {"ok": False, "summary": "0/2 pods Ready, both CrashLoopBackOff (exit 1)"}
    s = Snapshot(ns, app, app, pods, events, logs, helm, health=health)
    s.extra["env_names"] = sorted(sp["env"])
    s.extra["sections"] = [{"id": "deploy", "title": "Deployment env", "cmd": f"kubectl get deploy {app} -n {ns} -o yaml",
                            "lines": ["spec.template.spec.containers[0].env:"] + [
                                f"- name: {k}   # {v}" for k, v in sorted(sp["env"].items())],
                            "keys": [f"kubectl get deploy {app} -o yaml"]}]
    return s


def sim_oom(sp) -> Snapshot:
    ns, app = sp["ns"], sp["app"]
    lim, need = sp["mem_lim_mi"], sp["need_mi"]
    oom = lim < need
    node = "gke-harbor-pool-1-5f2c"
    helm = [hrow(5, "Dec 12 09:30", "deployed", "porter-app-0.41.2", "1.9.4", "Install complete")]
    sec = [{"id": "nodes", "title": "Node headroom", "cmd": "kubectl describe node gke-harbor-pool-1-5f2c",
            "lines": ["Allocatable:   cpu: 3920m   memory: 7480Mi",
                      "Allocated resources (requests):   cpu: 2410m (61%)   memory: 5050Mi (67%)",
                      "Headroom for new requests:        cpu: 1510m   memory: 2430Mi"],
            "keys": ["kubectl describe node gke-harbor-pool-1-5f2c", "kubectl describe nodes"]}]
    if oom:
        pods = [pod(app, "5b8f7c6d9-q2lwp", "0/1", "CrashLoopBackOff", 14, "2d", node, "OOMKilled", 137, "480m", f"{lim - 7}Mi", "10.8.0.14"),
                pod(app, "5b8f7c6d9-z7r4s", "1/1", "Running", 11, "2d", node, "OOMKilled", 137, "512m", f"{lim - 12}Mi", "10.8.0.15")]
        logs = {pods[0]["name"]: [
            "2026-12-19T13:40:02Z INFO  batch 8841 start partition=2026-12-18 rows=1214330",
            "2026-12-19T13:40:03Z INFO  loading partition into memory",
            "2026-12-19T13:40:19Z INFO  decoded 900000 rows (rss=231MiB)",
            "2026-12-19T13:40:24Z INFO  decoded 1100000 rows (rss=249MiB)"]}
        events = [ev("5m", "Warning", "OOMKilling", f"node/{node}", f"Memory cgroup out of memory: Killed process 4121 (python) total-vm:1042312kB, anon-rss:{(lim - 7) * 1024}kB"),
                  ev("5m", "Warning", "BackOff", f"pod/{pods[0]['name']}", "Back-off restarting failed container")]
        health = {"ok": False, "summary": f"OOMKilled again: working set hits the {lim}Mi limit (needs ~{need}Mi)"}
        sp["logs_previous"] = True
    else:
        pods = [pod(app, "6d4c8b7f5-a1xkj", "1/1", "Running", 0, "4m", node, cpu="470m", mem=f"{need - 105}Mi", ip="10.8.0.22"),
                pod(app, "6d4c8b7f5-t8nhd", "1/1", "Running", 0, "4m", node, cpu="455m", mem=f"{need - 110}Mi", ip="10.8.0.23")]
        logs = {pods[0]["name"]: [
            "2026-12-19T14:25:02Z INFO  batch 8842 start partition=2026-12-18 rows=1214330",
            "2026-12-19T14:25:34Z INFO  decoded 1214330 rows (rss=305MiB)",
            "2026-12-19T14:25:41Z INFO  batch 8842 complete in 39s"]}
        events = [ev("4m", "Normal", "Started", f"pod/{pods[0]['name']}", f"Started container {app}")]
        health = {"ok": True, "summary": f"Both pods Running; batch completes at ~{need - 105}Mi of a {lim}Mi limit"}
        sp["logs_previous"] = False
    if sp.get("replicas", 2) > 2 and oom:
        pods.append(pod(app, "5b8f7c6d9-x9c2m", "0/1", "CrashLoopBackOff", 1, "2m", node, "OOMKilled", 137, "490m", f"{lim - 9}Mi", "10.8.0.16"))
    s = Snapshot(ns, app, app, pods, events, logs, helm, health=health)
    s.extra["sections"] = sec
    s.extra["need_mi"], s.extra["lim_mi"] = need, lim
    return s


def sim_image(sp) -> Snapshot:
    ns, app = sp["ns"], sp["app"]
    reg = "123456789012.dkr.ecr.us-east-1.amazonaws.com/reports-web"
    good = sp["tag"] in sp["registry_tags"]
    helm = [hrow(21, "Dec 18 10:12", "superseded", "porter-app-0.41.2", "v2.13.2", "Upgrade complete"),
            hrow(22, "Dec 19 12:44", "deployed", "porter-app-0.41.2", sp["tag"], "Upgrade complete")]
    node = "ip-10-1-2-9.ec2.internal"
    if good:
        pods = healthy_row(app, 2, node)
        events = [ev("1m", "Normal", "Pulled", f"pod/{pods[0]['name']}", f"Successfully pulled image {reg}:{sp['tag']}")]
        logs = {pods[0]["name"]: [f"2026-12-19T14:27:10Z INFO  reports-web {sp['tag']} listening on :8080"]}
        health = {"ok": True, "summary": f"Rollout complete on {sp['tag']}, 2/2 Ready"}
        sp["logs_previous"] = False
    else:
        pods = [pod(app, "6c7d9b5f4-2hq8x", "1/1", "Running", 0, "1d", node, cpu="31m", mem="140Mi"),
                pod(app, "6c7d9b5f4-9vtk7", "1/1", "Running", 0, "1d", node, cpu="29m", mem="138Mi"),
                pod(app, "84f5b6d7c-p6wqn", "0/1", "ImagePullBackOff", 0, "21m", node, cpu="0m", mem="0Mi")]
        events = [ev("21m", "Normal", "Pulling", f"pod/{pods[2]['name']}", f'Pulling image "{reg}:{sp["tag"]}"'),
                  ev("21m", "Warning", "Failed", f"pod/{pods[2]['name']}", f'Failed to pull image "{reg}:{sp["tag"]}": rpc error: code = NotFound desc = failed to pull and unpack image: {reg}:{sp["tag"]}: not found'),
                  ev("21m", "Warning", "Failed", f"pod/{pods[2]['name']}", "Error: ErrImagePull"),
                  ev("3m", "Normal", "BackOff", f"pod/{pods[2]['name']}", f'Back-off pulling image "{reg}:{sp["tag"]}"')]
        logs = {pods[2]["name"]: ["Error from server (BadRequest): container \"reports-web\" in pod is waiting to start: trying and failing to pull image"]}
        health = {"ok": False, "summary": f"New ReplicaSet stuck: ImagePullBackOff on {sp['tag']}; 2 old pods still serving"}
        sp["logs_previous"] = False
    s = Snapshot(ns, app, app, pods, events, logs, helm, health=health)
    s.extra["sections"] = [{"id": "ecr", "title": "Registry tags", "cmd": "aws ecr list-images --repository-name reports-web",
                            "lines": ["imageTag"] + [f"  {t}" for t in sorted(sp["registry_tags"])] + [f"(no tag named {sp['tag']})" if not good else f"(tag {sp['tag']} present)"],
                            "keys": ["aws ecr list-images --repository-name reports-web"]}]
    s.extra["tags"] = sorted(sp["registry_tags"])
    return s


def sim_pending(sp) -> Snapshot:
    ns, app = sp["ns"], sp["app"]
    n_nodes = min(sp["node_max"], 5 if sp["node_max"] >= 5 else sp["node_max"])
    fits = sp["node_max"] >= 5
    helm = [hrow(9, "Dec 19 08:55", "deployed", "porter-app-0.41.2", "5.2.0", "Upgrade complete")]
    replicas = sp["replicas"]
    node = "ip-10-2-1-{}.ec2.internal"
    running = replicas if (fits or sp.get('cpu_cut')) else 4
    pods = []
    for i in range(running):
        pods.append(pod(app, f"7b6f5d8c9-r{i}k2x", "1/1", "Running", 0, "34m" if i < 4 else "2m", node.format(10 + i % n_nodes),
                        cpu="1810m" if not sp.get("cpu_cut") else "260m", mem="1.4Gi", ip=f"10.2.1.{40 + i}"))
    for i in range(running, replicas):
        pods.append(pod(app, f"7b6f5d8c9-p{i}w9z", "0/1", "Pending", 0, "19m", "<none>", cpu="0m", mem="0Mi", ip="<none>"))
    pend = [p for p in pods if p["status"] == "Pending"]
    events = []
    if pend:
        for p in pend:
            events.append(ev("19m", "Warning", "FailedScheduling", f"pod/{p['name']}", f"0/{sp['node_max']} nodes are available: {sp['node_max']} Insufficient cpu. preemption: 0/{sp['node_max']} nodes are available: {sp['node_max']} No preemption victims found for incoming pod."))
        events.append(ev("19m", "Normal", "NotTriggerScaleUp", f"pod/{pend[0]['name']}", "pod didn't trigger scale-up: 1 max node group size reached"))
    else:
        events.append(ev("2m", "Normal", "TriggeredScaleUp", f"pod/{pods[-1]['name']}", f"pod triggered scale-up: [{{eks-ingest-ng 3->{n_nodes} (max: {sp['node_max']})}}]"))
    if pend:
        health = {"ok": False, "summary": f"{len(pend)} of {replicas} pods Pending: no node has {sp['cpu_req_m']}m CPU free and the node group is at its maximum ({sp['node_max']})"}
    elif sp.get("cpu_cut"):
        health = {"ok": False, "summary": "All pods scheduled, but requests (250m) are far below real use (~1800m): CPU throttled ~70%, queue lag keeps growing", "degraded": True}
    else:
        health = {"ok": True, "summary": f"All {replicas} pods Running across {n_nodes} nodes; queue lag draining"}
    if sp.get("replicas_cut"):
        health = {"ok": False, "summary": "Pending gone only because capacity was cut to 4 replicas; consumers are still behind the queue", "degraded": True}
    s = Snapshot(ns, app, app, pods, events, {}, helm, health=health)
    s.extra["sections"] = [
        {"id": "nodegroup", "title": "Node group", "cmd": "aws eks describe-nodegroup --cluster-name atlas-prod --nodegroup-name eks-ingest-ng",
         "lines": ["scalingConfig:", "  minSize: 1", f"  maxSize: {sp['node_max']}", f"  desiredSize: {min(3, sp['node_max'])}",
                   "instanceTypes: [m5.xlarge]   # 4 vCPU, 3920m allocatable per node"],
         "keys": ["aws eks describe-nodegroup --cluster-name atlas-prod --nodegroup-name eks-ingest-ng"]},
        {"id": "quota", "title": "vCPU quota", "cmd": "aws service-quotas get-service-quota --service-code ec2 --quota-code L-1216C47A",
         "lines": ["Quota: Running On-Demand Standard instances  (vCPUs)", "  Value: 64", "  In use: 12", "  Needed to reach 5 nodes: 20 vCPU in total, inside the quota"],
         "keys": ["aws service-quotas get-service-quota --service-code ec2 --quota-code l-1216c47a"]},
        {"id": "autoscaler", "title": "Cluster autoscaler", "cmd": "kubectl -n kube-system logs deploy/cluster-autoscaler",
         "lines": ["I1219 14:02:11 scale_up.go: Pod ingest/etl-runner-...-p4w9z is unschedulable",
                   "I1219 14:02:11 scale_up.go: Skipping node group eks-ingest-ng - max node group size reached"] if pend else
                  ["I1219 14:24:51 scale_up.go: Scale-up: setting group eks-ingest-ng size to 5"],
         "keys": ["kubectl -n kube-system logs deploy/cluster-autoscaler", "kubectl logs deploy/cluster-autoscaler -n kube-system"]},
    ]
    s.extra["cpu_req_m"] = sp["cpu_req_m"]
    s.extra["node_max"] = sp["node_max"]
    s.extra["quota_ok"] = True
    return s


def sim_helm(sp) -> Snapshot:
    ns, app = sp["ns"], sp["app"]
    stuck = sp["helm_state"] == "pending-upgrade"
    helm = [hrow(6, "Dec 10 11:20", "superseded", "porter-app-0.41.2", "2.4.0", "Upgrade complete"),
            hrow(7, "Dec 17 15:48", "superseded" if not stuck and sp.get("rolled_back") else "deployed", "porter-app-0.41.2", "2.4.1", "Upgrade complete"),
            ]
    if stuck:
        helm.append(hrow(8, "Dec 19 13:05", "pending-upgrade", "porter-app-0.41.3", "2.5.0", "Preparing upgrade"))
    else:
        helm.append(hrow(8, "Dec 19 13:05", "superseded", "porter-app-0.41.3", "2.5.0", "Preparing upgrade"))
        helm.append(hrow(9, "Dec 19 14:31", "deployed", "porter-app-0.41.2", "2.4.1", "Rollback to 7"))
    pods = healthy_row(app, 2, "aks-nodepool1-30211647-vmss000002")
    for p in pods:
        p["age"] = "2d"
    events = [ev("1h", "Normal", "ScalingReplicaSet", f"deployment/{app}", "Scaled up replica set"),
              ev("1h12m", "Warning", "Killing", "job/ledger-sync-migrate", "Stopping container migrate (runner cancelled mid-upgrade)")]
    logs = {"ci/deploy#4412": [
        "$ helm upgrade --install ledger-sync porter/porter-app -n ledger --atomic --timeout 5m -f values.yaml",
        "Error: UPGRADE FAILED: another operation (install/upgrade/rollback) is in progress"]} if stuck else {
        "ci/deploy#4413": ["$ helm upgrade --install ledger-sync porter/porter-app -n ledger --atomic --timeout 5m -f values.yaml",
                           "Release \"ledger-sync\" has been upgraded. Happy Helming!"]}
    health = ({"ok": False, "summary": "Release stuck in pending-upgrade (rev 8): every new helm upgrade is rejected; old pods keep serving"} if stuck
              else {"ok": True, "summary": "Release deployed again (rev 9, rollback to 7); the next upgrade is accepted"})
    s = Snapshot(ns, app, app, pods, events, logs, helm, health=health)
    s.extra["helm_status"] = helm[-1]["status"]
    return s


def sim_probe(sp) -> Snapshot:
    ns, app = sp["ns"], sp["app"]
    node = "gke-birch-pool-2-91ab"
    fixed = sp["probe_port"] == sp["app_port"]
    helm = [hrow(31, "Dec 19 14:02", "deployed", "porter-app-0.41.2", "8.1.0", "Upgrade complete")]
    if fixed:
        pods = healthy_row(app, 3, node)
        events = [ev("1m", "Normal", "Started", f"pod/{pods[0]['name']}", f"Started container {app}")]
        logs = {pods[0]["name"]: [f"[server] listening on 0.0.0.0:{sp['app_port']}", "[server] GET /healthz 200 1ms"]}
        health = {"ok": True, "summary": "3/3 pods Ready, rollout complete, 0 failed probes"}
        sp["logs_previous"] = False
    else:
        pods = [pod(app, "5d8c6f7b4-k2j9q", "1/1", "Running", 0, "3d", node, ip="10.12.1.4"),
                pod(app, "5d8c6f7b4-v7h5t", "1/1", "Running", 0, "3d", node, ip="10.12.1.5"),
                pod(app, "7f9b5c8d6-m3x8n", "0/1", "Running", 0, "11m", node, ip="10.12.1.9"),
                pod(app, "7f9b5c8d6-c8d2w", "0/1", "Running", 0, "11m", node, ip="10.12.1.10")]
        events = [ev("10s", "Warning", "Unhealthy", f"pod/{pods[2]['name']}", f'Readiness probe failed: Get "http://10.12.1.9:{sp["probe_port"]}{sp["probe_path"]}": dial tcp 10.12.1.9:{sp["probe_port"]}: connect: connection refused'),
                  ev("10s", "Warning", "Unhealthy", f"pod/{pods[3]['name']}", f'Readiness probe failed: Get "http://10.12.1.10:{sp["probe_port"]}{sp["probe_path"]}": dial tcp 10.12.1.10:{sp["probe_port"]}: connect: connection refused'),
                  ev("11m", "Normal", "ScalingReplicaSet", f"deployment/{app}", "Scaled up replica set web-frontend-7f9b5c8d6 to 2")]
        logs = {pods[2]["name"]: [f"[server] listening on 0.0.0.0:{sp['app_port']}", "[server] ready, waiting for traffic"]}
        extra_slow = sp.get("probe_delay", 5) > 5
        health = {"ok": False, "summary": f"Rollout stuck at 2/4 new pods Ready=false; probe hits :{sp['probe_port']} but the app listens on :{sp['app_port']}" + ("; a longer delay only postpones the same failure" if extra_slow else "")}
        sp["logs_previous"] = False
    s = Snapshot(ns, app, app, pods, events, logs, helm, health=health)
    s.extra["probe_port"], s.extra["app_port"] = sp["probe_port"], sp["app_port"]
    s.extra["sections"] = [{"id": "rollout", "title": "Rollout status", "cmd": f"kubectl rollout status deploy/{app} -n {ns}",
                            "lines": ["Waiting for deployment \"web-frontend\" rollout to finish: 2 out of 4 new replicas have been updated..."] if not fixed else
                            ['deployment "web-frontend" successfully rolled out'],
                            "keys": [f"kubectl rollout status deploy/{app}"]}]
    return s


def sim_iam(sp) -> Snapshot:
    ns, app = sp["ns"], sp["app"]
    ok = sp["trust_sub"] == f"system:serviceaccount:{ns}:{sp['sa']}"
    node = "ip-10-3-8-12.ec2.internal"
    helm = [hrow(4, "Dec 15 10:00", "deployed", "porter-app-0.41.2", "1.2.7", "Install complete")]
    if ok:
        pods = [pod(app, "28912800-xk4pl", "0/1", "Completed", 0, "1m", node, ip="10.3.8.30", cpu="0m", mem="0Mi")]
        events = [ev("1m", "Normal", "Completed", f"job/{app}", "Job completed")]
        logs = {pods[0]["name"]: ["2026-12-19T14:30:02Z INFO  assumed role report-exporter-s3 via web identity",
                                  "2026-12-19T14:30:09Z INFO  wrote s3://juniper-reports-prod/2026-12-19/weekly.csv (4.2 MiB)"]}
        health = {"ok": True, "summary": "Export job Completed; report written to the prod bucket"}
        sp["logs_previous"] = False
    else:
        pods = [pod(app, "28912800-xk4pl", "0/1", "Error", 3, "42m", node, "Error", 1, ip="10.3.8.30", cpu="0m", mem="0Mi")]
        events = [ev("41m", "Warning", "BackoffLimitExceeded", f"job/{app}", "Job has reached the specified backoff limit")]
        logs = {pods[0]["name"]: [
            "2026-12-19T13:00:02Z INFO  weekly export starting",
            "botocore.exceptions.ClientError: An error occurred (AccessDenied) when calling the AssumeRoleWithWebIdentity operation: Not authorized to perform sts:AssumeRoleWithWebIdentity"]}
        health = {"ok": False, "summary": "Export job failed (backoff limit): the pod cannot assume its AWS role"}
        sp["logs_previous"] = False
    s = Snapshot(ns, app, app, pods, events, logs, helm, health=health)
    s.extra["sa_expected"] = f"system:serviceaccount:{ns}:{sp['sa']}"
    s.extra["trust_sub"] = sp["trust_sub"]
    s.extra["sections"] = [
        {"id": "sa", "title": "Service account", "cmd": f"kubectl get sa {sp['sa']} -n {ns} -o yaml",
         "lines": ["metadata:", f"  name: {sp['sa']}", f"  namespace: {ns}", "  annotations:",
                   "    eks.amazonaws.com/role-arn: arn:aws:iam::123456789012:role/report-exporter-s3"],
         "keys": [f"kubectl get sa {sp['sa']} -o yaml"]},
        {"id": "iam", "title": "IAM trust policy", "cmd": "aws iam get-role --role-name report-exporter-s3",
         "lines": ["AssumeRolePolicyDocument:", '  Principal: { Federated: "arn:aws:iam::123456789012:oidc-provider/oidc.eks.us-east-1.amazonaws.com/id/EXAMPLE0F3A" }',
                   "  Action: sts:AssumeRoleWithWebIdentity", "  Condition:", "    StringEquals:",
                   f'      oidc.eks.us-east-1.amazonaws.com/id/EXAMPLE0F3A:sub: "{sp["trust_sub"]}"'],
         "keys": ["aws iam get-role --role-name report-exporter-s3"]}]
    return s


SIMS = {"env": sim_env, "oom": sim_oom, "image": sim_image, "pending": sim_pending,
        "helm": sim_helm, "probe": sim_probe, "iam": sim_iam}


def render(spec) -> Snapshot:
    sp = dict(spec)
    s = SIMS[sp["kind"]](sp)
    s.sections = render_sections(sp, s)
    return s
