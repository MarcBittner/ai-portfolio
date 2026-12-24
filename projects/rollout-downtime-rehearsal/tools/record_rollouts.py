"""Record what the real Deployment controller does, one event at a time.

Needs a reachable kube-apiserver and kube-controller-manager (controllers deployment and
replicaset are enough, no nodes) and kubectl. This script plays the kubelet: it marks one pod
ready, waits until the controller has settled, and writes down both ReplicaSets.

    KUBECONFIG=... python tools/record_rollouts.py tests/fixtures/controller_trace.json
"""

import json
import subprocess
import sys
import time

NODE = "recorder"


def kubectl(*args, stdin=None):
    done = subprocess.run(["kubectl", *args], check=False, input=stdin, capture_output=True, text=True)
    if done.returncode:
        raise SystemExit(f"kubectl {' '.join(args)}: {done.stderr}")
    return done.stdout


def deployment(image, replicas, surge, unavailable):
    spec = {
        "selector": {"matchLabels": {"app": "probe"}},
        "strategy": {
            "type": "RollingUpdate",
            "rollingUpdate": {"maxSurge": surge, "maxUnavailable": unavailable},
        },
        "template": {
            "metadata": {"labels": {"app": "probe"}},
            "spec": {"nodeName": NODE, "containers": [{"name": "c", "image": image}]},
        },
    }
    if replicas is not None:
        spec["replicas"] = replicas
    return json.dumps(
        {"apiVersion": "apps/v1", "kind": "Deployment", "metadata": {"name": "probe"}, "spec": spec}
    )


def replica_sets():
    sets = {"old": {"spec": 0, "available": 0}, "new": {"spec": 0, "available": 0}}
    for rs in json.loads(kubectl("get", "rs", "-o", "json"))["items"]:
        image = rs["spec"]["template"]["spec"]["containers"][0]["image"]
        sets[image] = {"spec": rs["spec"]["replicas"], "available": rs["status"].get("availableReplicas", 0)}
    return sets


def settle():
    last, same = None, 0
    while same < 4:
        time.sleep(0.25)
        for pod in pods():
            if pod["metadata"].get("deletionTimestamp"):
                kubectl("delete", "pod", pod["metadata"]["name"], "--grace-period=0", "--force")
        now = replica_sets()
        same = same + 1 if now == last else 0
        last = now
    replicas = json.loads(kubectl("get", "deploy", "probe", "-o", "json"))["spec"]["replicas"]
    return {"replicas": replicas, **last}


def pods(image=None):
    items = json.loads(kubectl("get", "pods", "-o", "json"))["items"]
    return [p for p in items if image is None or p["spec"]["containers"][0]["image"] == image]


def make_ready(pod):
    stamp = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    status = {
        "phase": "Running",
        "conditions": [{"type": "Ready", "status": "True", "lastTransitionTime": stamp}],
    }
    kubectl("patch", "pod", pod["metadata"]["name"], "--subresource=status", "-p", json.dumps({"status": status}))


def unready(image):
    return [
        p
        for p in pods(image)
        if not p["metadata"].get("deletionTimestamp")
        and not any(c["type"] == "Ready" and c["status"] == "True" for c in p["status"].get("conditions", []))
    ]


def record(name, git_before, live, git_after, surge, unavailable, script=(), server_side=False):
    """script: {number of new pods made ready: ("scale", n) | ("undo",) | ("stop",)}"""
    apply = ["apply", "-f", "-"]
    if server_side:
        apply += ["--server-side", "--force-conflicts"]
    kubectl("delete", "deploy,rs,pod", "--all", "--grace-period=0", "--force")
    time.sleep(1)
    kubectl(*apply, stdin=deployment("old", git_before, surge, unavailable))
    settle()
    if live != git_before:
        kubectl("scale", "deploy/probe", f"--replicas={live}")
        settle()
    for pod in unready("old"):
        make_ready(pod)
    steps = [{"event": "start", **settle()}]
    kubectl(*apply, stdin=deployment("new", git_after, surge, unavailable))
    steps.append({"event": "apply", **settle()})
    script, made = dict(script), 0
    target = "new"
    while True:
        action = script.pop(made, None)
        if action and action[0] == "stop":
            break
        if action and action[0] == "scale":
            kubectl("scale", "deploy/probe", f"--replicas={action[1]}")
            steps.append({"event": f"scale {action[1]}", **settle()})
        if action and action[0] == "undo":
            kubectl("rollout", "undo", "deploy/probe")
            target = "old"
            steps.append({"event": "undo", **settle()})
        waiting = unready(target)
        if not waiting:
            break
        make_ready(waiting[0])
        made += 1
        steps.append({"event": f"ready {target}", **settle()})
    print(name, len(steps), steps[-1], flush=True)
    return {
        "name": name,
        "git_before": git_before,
        "git_after": git_after,
        "live": live,
        "server_side": server_side,
        "maxSurge": surge,
        "maxUnavailable": unavailable,
        "steps": steps,
    }


def main(path):
    kubectl("apply", "-f", "-", stdin=json.dumps({"apiVersion": "v1", "kind": "Node", "metadata": {"name": NODE}}))
    version = json.loads(kubectl("version", "-o", "json"))["serverVersion"]["gitVersion"]
    traces = [
        record("defaults on 4", 4, 4, 4, "25%", "25%"),
        record("defaults on 3 round to surge 1, unavailable 0", 3, 3, 3, "25%", "25%"),
        record("defaults on 10", 10, 10, 10, "25%", "25%"),
        record("surge only", 5, 5, 5, 1, 0),
        record("surge 100%", 4, 4, 4, "100%", 0),
        record("no surge", 6, 6, 6, 0, 2),
        record("both round to zero", 3, 3, 3, "0%", "25%"),
        record("autoscaled to 8, git says 3", 3, 8, 3, "25%", "25%"),
        record("autoscaled to 8, replicas deleted from git", 3, 8, None, "25%", "25%"),
        record("autoscaled to 8, git never had replicas", None, 8, None, "25%", "25%"),
        record("server-side apply, git says 3", 3, 8, 3, "25%", "25%", server_side=True),
        record("server-side apply, replicas deleted from git", 3, 8, None, "25%", "25%", server_side=True),
        record("scaled up half way", 6, 6, 6, 2, 1, {3: ("scale", 12)}),
        record("scaled down half way", 10, 10, 10, 3, 2, {4: ("scale", 6)}),
        record("new version never ready", 8, 8, 8, "25%", "25%", {0: ("stop",)}),
        record("undo after two ready", 8, 8, 8, "25%", "25%", {2: ("undo",)}),
        record("undo with none ready", 6, 6, 6, 2, 1, {0: ("undo",)}),
    ]
    with open(path, "w") as out:
        json.dump({"controller": version, "traces": traces}, out, indent=1)
        out.write("\n")


if __name__ == "__main__":
    main(sys.argv[1])
