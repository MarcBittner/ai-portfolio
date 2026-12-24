"""Run the invented site on a real Kubernetes control plane and record what `kubectl drain` does.

    python tools/real_cluster.py BIN_DIR export   writes src/patchwindow/sample.yaml
    python tools/real_cluster.py BIN_DIR record [as_is repaired node_lost edges runbook]
                                                  writes tests/recorded/drains.json

BIN_DIR holds etcd, kube-apiserver, kube-controller-manager, kube-scheduler and kubectl. Only the
kubelets are pretended: a thread marks scheduled pods Ready and removes terminated ones.
"""

import json
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from pathlib import Path

import demo_site
import httpx
import yaml

ROOT = Path(__file__).resolve().parent.parent
EXPORT_KINDS = "nodes,pods,pdb,pv,pvc,deploy,rs,sts,ds"
START = {(w[0], w[1]): w[5] for w in demo_site.WORKLOADS}
ORDER = [n[0] for n in demo_site.NODES]


def stamp(dt):
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class Cluster:
    def __init__(self, bin_dir):
        self.bin = Path(bin_dir)
        self.dir = Path(tempfile.mkdtemp(prefix="real-cluster-"))
        self.port = free_port()
        self.procs, self.stop, self.broken = [], threading.Event(), set()
        self.lost = set()
        d = self.dir
        subprocess.run(["openssl", "genrsa", "-out", d / "sa.key", "2048"], check=True, capture_output=True)
        (d / "tokens.csv").write_text('demo,demo,1,"system:masters"\n')
        self.config = d / "kubeconfig"
        self.config.write_text(yaml.safe_dump({
            "apiVersion": "v1", "kind": "Config", "current-context": "c",
            "clusters": [{"name": "c", "cluster": {"server": f"https://127.0.0.1:{self.port}", "insecure-skip-tls-verify": True}}],
            "users": [{"name": "u", "user": {"token": "demo"}}],
            "contexts": [{"name": "c", "context": {"cluster": "c", "user": "u"}}]}))
        client, peer = free_port(), free_port()
        self.run("etcd", "--data-dir", d / "etcd", "--listen-client-urls", f"http://127.0.0.1:{client}",
                 "--advertise-client-urls", f"http://127.0.0.1:{client}", "--listen-peer-urls", f"http://127.0.0.1:{peer}",
                 "--initial-advertise-peer-urls", f"http://127.0.0.1:{peer}", "--initial-cluster", f"default=http://127.0.0.1:{peer}")
        self.run("kube-apiserver", f"--etcd-servers=http://127.0.0.1:{client}", f"--secure-port={self.port}",
                 "--bind-address=127.0.0.1", f"--cert-dir={d / 'certs'}", f"--token-auth-file={d / 'tokens.csv'}",
                 "--authorization-mode=RBAC", "--service-account-issuer=https://demo", "--service-cluster-ip-range=10.96.0.0/16",
                 f"--service-account-key-file={d / 'sa.key'}", f"--service-account-signing-key-file={d / 'sa.key'}",
                 "--disable-admission-plugins=ServiceAccount")
        # The server certificate is self-signed and made for this run on this machine.
        self.http = httpx.Client(base_url=f"https://127.0.0.1:{self.port}", verify=False, trust_env=False,
                                 headers={"Authorization": "Bearer demo"}, timeout=20)
        self.wait(lambda: self.http.get("/readyz").status_code == 200, "api server")
        self.run("kube-controller-manager", f"--kubeconfig={self.config}", "--leader-elect=false", "--secure-port=0",
                 "--node-monitor-grace-period=1h")

    def run(self, name, *args):
        with open(self.dir / f"{name}.log", "w") as log:
            self.procs.append(subprocess.Popen([self.bin / name, *map(str, args)], stdout=log, stderr=log, cwd=self.dir))

    def close(self):
        self.stop.set()
        for p in reversed(self.procs):
            p.kill()
            p.wait()
        shutil.rmtree(self.dir, ignore_errors=True)

    def wait(self, ready, what, seconds=60):
        end = time.time() + seconds
        while time.time() < end:
            try:
                if ready():
                    return
            except httpx.HTTPError:
                pass
            time.sleep(0.3)
        raise SystemExit(f"timed out waiting for {what}; logs in {self.dir}")

    def kubectl(self, *args, stdin=None, check=True):
        r = subprocess.run([self.bin / "kubectl", f"--kubeconfig={self.config}", *args], input=stdin, text=True,
                           capture_output=True, check=False)
        if check and r.returncode:
            raise SystemExit(f"kubectl {args}: {r.stderr}")
        return r

    def pods(self):
        return self.http.get("/api/v1/pods").json()["items"]

    def patch_status(self, path, status):
        self.http.patch(f"{path}/status", json={"status": status},
                        headers={"Content-Type": "application/strategic-merge-patch+json"})

    def start_scheduler(self):
        self.run("kube-scheduler", f"--kubeconfig={self.config}", "--leader-elect=false", "--secure-port=0")

    def kubelets(self):
        base = datetime.now(UTC) - timedelta(days=9)
        while not self.stop.is_set():
            try:
                for p in self.pods():
                    self.kubelet_step(p, base)
            except (httpx.HTTPError, KeyError, ValueError):
                pass
            time.sleep(0.4)

    def kubelet_step(self, p, base):
        m, path = p["metadata"], f"/api/v1/namespaces/{p['metadata']['namespace']}/pods/{p['metadata']['name']}"
        if m.get("deletionTimestamp"):
            self.http.request("DELETE", path, json={"gracePeriodSeconds": 0})
        elif p["spec"].get("nodeName") and p["status"]["phase"] == "Pending":
            app = m.get("labels", {}).get("app", "")
            broken = m["name"] in self.broken
            up = stamp(base + timedelta(seconds=START.get((m["namespace"], app), 5)))
            began = stamp(base)
            name = p["spec"]["containers"][0]["name"]
            ready = "False" if broken else "True"
            self.patch_status(path, {
                "phase": "Running", "startTime": began,
                "conditions": [
                    {"type": "PodScheduled", "status": "True", "lastTransitionTime": began},
                    {"type": "Initialized", "status": "True", "lastTransitionTime": began},
                    {"type": "ContainersReady", "status": ready, "lastTransitionTime": up},
                    {"type": "Ready", "status": ready, "lastTransitionTime": up}],
                "containerStatuses": [{
                    "name": name, "image": p["spec"]["containers"][0]["image"], "imageID": "", "ready": not broken,
                    "restartCount": 211 if broken else 0,
                    "state": {"waiting": {"reason": "CrashLoopBackOff", "message": "back-off 5m0s restarting failed container"}}
                    if broken else {"running": {"startedAt": began}}}]})

    def load(self, extra=()):
        docs = [*demo_site.manifests(), *extra]
        self.kubectl("create", "-f", "-", stdin=yaml.safe_dump_all(docs))
        for d in docs:
            if d["kind"] == "Node":
                self.patch_status(f"/api/v1/nodes/{d['metadata']['name']}", {"conditions": [
                    {"type": "Ready", "status": "True", "reason": "KubeletReady", "message": "kubelet is posting ready status",
                     "lastHeartbeatTime": stamp(datetime.now(UTC)), "lastTransitionTime": stamp(datetime.now(UTC))}]})
        want = {(w[0], w[1]): list(w[6]) for w in demo_site.WORKLOADS if w[6]}
        count = sum(map(len, want.values()))
        self.wait(lambda: sum(1 for p in self.pods() if (p["metadata"]["namespace"], p["metadata"].get("labels", {}).get("app")) in want) == count,
                  "pods")
        for p in sorted(self.pods(), key=lambda p: p["metadata"]["name"]):
            m = p["metadata"]
            nodes = want.get((m["namespace"], m.get("labels", {}).get("app")))
            if nodes:
                self.http.post(f"/api/v1/namespaces/{m['namespace']}/pods/{m['name']}/binding", json={
                    "apiVersion": "v1", "kind": "Binding", "metadata": {"name": m["name"]},
                    "target": {"apiVersion": "v1", "kind": "Node", "name": nodes.pop(0)}}).raise_for_status()
        self.start_scheduler()
        threading.Thread(target=self.kubelets, daemon=True).start()
        self.settle()

    def settle(self):
        def waiting():
            return [p["metadata"]["name"] for p in self.pods() if p["metadata"]["name"] not in self.broken
                    and not any(c["type"] == "Ready" and c["status"] == "True" for c in p["status"].get("conditions", []))]
        try:
            self.wait(lambda: not waiting(), "pods Ready", 20)
        except SystemExit as e:
            raise SystemExit(f"{e}: {waiting()}") from None
        time.sleep(1.5)

    def budgets(self):
        out = {}
        for b in self.http.get("/apis/policy/v1/poddisruptionbudgets").json()["items"]:
            s = b["status"]
            out[f"{b['metadata']['namespace']}/{b['metadata']['name']}"] = [
                s["expectedPods"], s["desiredHealthy"], s["currentHealthy"], s["disruptionsAllowed"]]
        return out

    def drain(self, node, back=True, timeout="7s"):
        step = {"node": node, "budgets": self.budgets(),
                "before": sorted(tag(p) for p in self.pods() if p["spec"].get("nodeName") == node)}
        r = self.kubectl("drain", node, "--ignore-daemonsets", "--delete-emptydir-data", f"--timeout={timeout}", check=False)
        step["exit"] = r.returncode
        text = r.stdout + r.stderr
        step["output"] = list(dict.fromkeys(line for line in text.splitlines() if line))
        time.sleep(2)
        step["pending"] = {tag(p): next((c.get("message", "") for c in p["status"]["conditions"] if c["type"] == "PodScheduled"), "")
                           for p in self.pods() if p["status"]["phase"] == "Pending"}
        step["placed"] = sorted([tag(p), p["spec"]["nodeName"]] for p in self.pods()
                                if p["spec"].get("nodeName") and p["metadata"].get("labels", {}).get("app") not in (None, "kube-proxy", "node-exporter"))
        if back:
            self.kubectl("uncordon", node)
            self.settle()
        return step


def tag(p):
    m = p["metadata"]
    owner = (m.get("ownerReferences") or [{}])[0].get("kind")
    name = re.sub(r"-[a-z0-9]+-[a-z0-9]{5}$", "", m["name"]) if owner == "ReplicaSet" else m["name"]
    return f"{m['namespace']}/{name}"


def as_is(bin_dir):
    c = Cluster(bin_dir)
    try:
        c.broken = {"historian-db-2"}
        c.load()
        return [c.drain(n) for n in ORDER]
    finally:
        c.close()


def repaired(bin_dir, lose=None):
    c = Cluster(bin_dir)
    try:
        c.load()
        c.kubectl("scale", "-n", "scada", "deploy/iccp-link", "--replicas=2")
        c.kubectl("scale", "-n", "adms", "deploy/training-simulator", "--replicas=0")
        c.settle()
        if lose:
            first = c.drain(lose, back=False)
            return [first, c.drain("wrk-2", back=False)]
        return [c.drain(n) for n in ORDER]
    finally:
        c.close()


def node_lost(bin_dir):
    return repaired(bin_dir, "wrk-1")


def runbook(bin_dir):
    """The commands the app writes for the repaired site, typed into a real cluster one after the other."""
    sys.path.insert(0, str(ROOT / "src"))
    from patchwindow.advise import Request, rehearse
    from patchwindow.sample import sample_objects, sample_request
    ops = [{"op": "repair", "pod": "scada/historian-db-2"}, {"op": "budget", "name": "scada/iccp-link", "max_unavailable": 1},
           {"op": "agree", "id": "scada/iccp-link", "minutes": 3}, {"op": "new_budget", "id": "oms/map-tiles", "min_available": 1},
           {"op": "scale", "id": "adms/training-simulator", "to": 0}, {"op": "order", "node": "cmp-2", "before": "cmp-1"}]
    result = rehearse(sample_objects(), Request(**sample_request(), ops=ops))
    c = Cluster(bin_dir)
    try:
        c.load()
        out = []
        for line in result["runbook"].splitlines():
            if line.startswith("kubectl"):
                r = subprocess.run(["bash", "-c", line], capture_output=True, text=True, check=False,
                                   env={"PATH": f"{c.bin}:/usr/bin:/bin", "KUBECONFIG": str(c.config), "HOME": str(c.dir)}, timeout=40)
                print(r.returncode, line, r.stderr[-200:] if r.returncode else "", flush=True)
                out.append({"command": line, "exit": r.returncode, "error": r.stderr if r.returncode else ""})
                if "uncordon" in line:
                    c.settle()
        time.sleep(3)
        return {"ops": ops, "commands": out, "budgets_after": c.budgets()}
    finally:
        c.close()


def edges(bin_dir):
    """Budget arithmetic for replica counts and rules, plus the two cases kubectl refuses outright."""
    c = Cluster(bin_dir)
    try:
        extra = [{"apiVersion": "v1", "kind": "Namespace", "metadata": {"name": "edge"}}]
        rules = [(3, "maxUnavailable", "30%"), (3, "minAvailable", "50%"), (5, "maxUnavailable", "10%"),
                 (2, "minAvailable", 3), (4, "maxUnavailable", 0), (1, "maxUnavailable", 5)]
        for i, (replicas, key, value) in enumerate(rules):
            w = demo_site.workload("edge", f"rule-{i}", "Deployment", 0.1, 0.1, 1, ["x"] * replicas, {"cp": True})
            w.append({"apiVersion": "policy/v1", "kind": "PodDisruptionBudget", "metadata": {"name": f"rule-{i}", "namespace": "edge"},
                      "spec": {"selector": {"matchLabels": {"app": f"rule-{i}"}}, key: value}})
            extra += w
        c.load(extra)
        budgets = c.budgets()
        out = {"rules": [[r, k, v, budgets[f"edge/rule-{i}"]] for i, (r, k, v) in enumerate(rules)]}
        bare = {"apiVersion": "v1", "kind": "Pod", "metadata": {"name": "debug-shell", "namespace": "edge"},
                "spec": {"nodeName": "cmp-2", "containers": [{"name": "sh", "image": "registry.site.example/shell:1"}]}}
        c.kubectl("create", "-f", "-", stdin=yaml.safe_dump(bare))
        c.settle()
        out["bare"] = c.drain("cmp-2")
        c.kubectl("create", "pdb", "everything", "-n", "adms", "--selector=app=power-flow", "--max-unavailable=1")
        c.kubectl("create", "pdb", "everything-too", "-n", "adms", "--selector=app=power-flow", "--max-unavailable=1")
        time.sleep(2)
        out["two_budgets"] = c.drain("cmp-1")
        return out
    finally:
        c.close()


def export(bin_dir):
    c = Cluster(bin_dir)
    try:
        c.broken = {"historian-db-2"}
        c.load()
        (ROOT / "src/patchwindow/sample.yaml").write_text(c.kubectl("get", EXPORT_KINDS, "-A", "-o", "yaml").stdout)
    finally:
        c.close()


if __name__ == "__main__":
    bins, what = Path(sys.argv[1]).resolve(), sys.argv[2]
    if what == "export":
        export(bins)
    else:
        target = ROOT / "tests/recorded/drains.json"
        recorded = json.loads(target.read_text()) if target.exists() else {}
        scenarios = {"as_is": as_is, "repaired": repaired, "node_lost": node_lost, "edges": edges, "runbook": runbook}
        names = sys.argv[3:] or list(scenarios)
        with ThreadPoolExecutor(2) as pool:
            recorded |= dict(zip(names, pool.map(lambda n: scenarios[n](bins), names), strict=True))
        version = subprocess.run([bins / "kubectl", "version", "--client", "-o", "json"], capture_output=True, text=True,
                                 check=True).stdout
        recorded["kubernetes"] = json.loads(version)["clientVersion"]["gitVersion"]
        target.write_text(json.dumps(recorded, indent=1) + "\n")
