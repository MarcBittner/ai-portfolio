"""Compares the rules with the control plane of a real cluster. Run by hand, on a cluster you can throw away:

    KUBECTL="docker exec -i k3 kubectl" PYTHONPATH=src python tests/cluster_check.py

It needs no images: a pod that has been created but cannot start is enough. It replaces objects in kube-system.
"""
import json
import os
import shlex
import subprocess
import time
from datetime import datetime

import yaml
from fastapi.testclient import TestClient

from coldstart.clock import next_try
from coldstart.main import app

KUBECTL = shlex.split(os.environ.get("KUBECTL", "kubectl"))
KNOWN = {"Namespace", "Service", "Deployment", "StatefulSet", "DaemonSet", "ValidatingWebhookConfiguration"}
ORDER = ["Namespace", "Service", "ValidatingWebhookConfiguration"]


def kubectl(*args, stdin=""):
    r = subprocess.run([*KUBECTL, *args], input=stdin, capture_output=True, text=True, check=False)
    if r.returncode:
        raise SystemExit(r.stderr)
    return r.stdout


def names(docs):
    return {f"{d['metadata'].get('namespace')}/{d['metadata']['name']}" for d in docs if d["kind"] in ("Deployment", "StatefulSet", "DaemonSet")}


def blackout_and_start(text):
    docs = [d for d in yaml.safe_load_all(text) if d["kind"] in KNOWN]
    spaces = [d["metadata"]["name"] for d in docs if d["kind"] == "Namespace"]
    kubectl("delete", "validatingwebhookconfiguration", "image-signature-check", "--ignore-not-found")
    kubectl("delete", "deploy,sts,ds", "--all", "-n", "kube-system", "--now")
    kubectl("delete", "ns", "--ignore-not-found", "--now", *spaces)
    docs.sort(key=lambda d: ORDER.index(d["kind"]) if d["kind"] in ORDER else 9)
    kubectl("apply", "-f", "-", stdin=yaml.safe_dump_all(docs))
    return docs


def created(docs):
    out = set()
    for p in json.loads(kubectl("get", "pods", "-A", "-o", "json"))["items"]:
        out |= {w for w in names(docs) if w == f"{p['metadata']['namespace']}/{p['metadata']['labels'].get('app')}"}
    return out


def expected(answer, state):
    """Workloads whose pods the rules say the cluster agrees to create while the checker is down."""
    return {w for w, x in answer[state].items() if not any(s["phase"] == "admission" for s in x["steps"])}


api = TestClient(app)
q = api.get("/api/sample").json()
first = api.post("/api/plan", json=q).json()
plan = api.post("/api/plan", json=q | {"chosen": [f["id"] for f in first["advice"]["fixes"]]}).json()

docs = blackout_and_start(q["files"])
time.sleep(8)
assert created(docs) == {"kube-system/node-network", "kube-system/cluster-dns", "kube-system/secrets-driver", "kube-system/gpu-device-plugin"} == expected(first, "now")
print("as it is: pods are created for the same", len(created(docs)), "of", len(names(docs)), "workloads as in the app")

docs = blackout_and_start(plan["files"])
time.sleep(8)
free = {w for w in names(docs) if w.split("/")[0] in ("kube-system", "security", "registry")}
assert created(docs) == free
assert {w for w in names(docs) if any(s["phase"] == "admission" for s in plan["after"][w]["steps"])} == names(docs) - free
print("with the advice: the real API server takes the changed files, and pods are created for the", len(free), "workloads that need no checker")

began = datetime.fromisoformat(json.loads(kubectl("get", "deploy", "orders", "-n", "shop", "-o", "json"))["metadata"]["creationTimestamp"])
while (up := time.time() - began.timestamp()) < 24:
    time.sleep(0.5)
kubectl("delete", "validatingwebhookconfiguration", "image-signature-check")
while "shop/orders" not in created(docs):
    time.sleep(0.5)
pod = min(p["metadata"]["creationTimestamp"] for p in json.loads(kubectl("get", "pods", "-n", "shop", "-l", "app=orders", "-o", "json"))["items"])
took = datetime.fromisoformat(pod).timestamp() - began.timestamp()
print(f"the checker stops blocking after {up:.0f} s: the pod is created after {took:.0f} s, the app says {next_try('admission', 0, up):.0f} s")
assert abs(took - next_try("admission", 0, up)) <= 4
