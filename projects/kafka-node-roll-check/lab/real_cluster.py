"""Starts a real Kafka cluster and a real Kubernetes control plane as plain processes.

There is no kubelet: the caller plays it. Pods, budgets and evictions are judged by the real
kube-apiserver and disruption controller.
"""
import json
import os
import shutil
import signal
import socket
import subprocess
import time
import urllib.error
import urllib.request
from pathlib import Path

ZONES = ("us-east-1a", "us-east-1b", "us-east-1c")


def wait_for(test, seconds: float, what: str, pause: float = 0.1):
    end = time.time() + seconds
    while time.time() < end:
        if test():
            return
        time.sleep(pause)
    raise TimeoutError(what)


def port_open(port: int) -> bool:
    with socket.socket() as s:
        s.settimeout(0.3)
        return s.connect_ex(("127.0.0.1", port)) == 0


class Kafka:
    """One controller (node 100) and n brokers, racks spread over three zones."""

    def __init__(self, home: Path, work: Path, n: int, base_port: int, heap: str = "256m"):
        self.home, self.work, self.n, self.base = home, work, n, base_port
        self.env = {**os.environ, "KAFKA_HEAP_OPTS": f"-Xms{heap} -Xmx{heap}", "KAFKA_JMX_OPTS": " "}
        self.proc: dict[int, subprocess.Popen] = {}
        shutil.rmtree(work, ignore_errors=True)
        work.mkdir(parents=True)

    @property
    def bootstrap(self) -> str:
        return ",".join(f"127.0.0.1:{self.base + i}" for i in range(self.n))

    def _config(self, i: int) -> Path:
        quorum = f"100@127.0.0.1:{self.base + 90}"
        lines = [f"node.id={i}", f"controller.quorum.voters={quorum}", "controller.listener.names=CONTROLLER",
                 "listener.security.protocol.map=CONTROLLER:PLAINTEXT,PLAINTEXT:PLAINTEXT",
                 f"log.dirs={self.work}/data-{i}", "offsets.topic.replication.factor=3",
                 "default.replication.factor=3", "min.insync.replicas=2", "auto.create.topics.enable=false",
                 "group.initial.rebalance.delay.ms=0", "num.network.threads=2", "num.io.threads=4",
                 "replication.quota.window.num=5"]
        if i == 100:
            lines += ["process.roles=controller", f"listeners=CONTROLLER://127.0.0.1:{self.base + 90}"]
        else:
            lines += ["process.roles=broker", f"listeners=PLAINTEXT://127.0.0.1:{self.base + i}",
                      f"advertised.listeners=PLAINTEXT://127.0.0.1:{self.base + i}", f"broker.rack={ZONES[i % 3]}"]
        path = self.work / f"{i}.properties"
        path.write_text("\n".join(lines) + "\n")
        return path

    def start(self, i: int):
        env = {**self.env, "LOG_DIR": f"{self.work}/logs-{i}"}
        log = open(self.work / f"{i}.log", "ab")  # noqa: SIM115
        self.proc[i] = subprocess.Popen(
            [self.home / "bin/kafka-server-start.sh", self.work / f"{i}.properties"],
            stdout=log, stderr=log, env=env, start_new_session=True)

    def started(self, i: int, times: int) -> bool:
        return (self.work / f"{i}.log").read_text(errors="replace").count("Kafka Server started") >= times

    def start_all(self):
        cluster_id = "bGFiLWxhYi1sYWItbGFiMQ"
        ids = [100, *range(self.n)]
        running = [subprocess.Popen([self.home / "bin/kafka-storage.sh", "format", "-t", cluster_id,
                                     "-c", self._config(i)], stdout=subprocess.DEVNULL, env=self.env) for i in ids]
        if any(p.wait() for p in running):
            raise RuntimeError("kafka-storage.sh format failed")
        for i in ids:
            self.start(i)
        wait_for(lambda: all(port_open(self.base + i) for i in range(self.n)), 60, "brokers did not start")

    def stop(self, i: int):
        """SIGTERM, as the kubelet sends it, and wait for the controlled shutdown."""
        os.killpg(self.proc[i].pid, signal.SIGTERM)
        self.proc[i].wait(timeout=60)

    def tool(self, name: str, *args: str) -> str:
        return subprocess.run([self.home / "bin" / name, "--bootstrap-server", self.bootstrap, *args],
                              capture_output=True, text=True, check=True, env=self.env).stdout

    def kill_all(self):
        for p in self.proc.values():
            if p.poll() is None:
                os.killpg(p.pid, signal.SIGKILL)


class Kube:
    """etcd, kube-apiserver and the disruption controller."""

    def __init__(self, envtest: Path, kcm: Path, work: Path, base_port: int):
        self.bin, self.kcm, self.work, self.base = envtest, kcm, work, base_port
        self.procs: list[subprocess.Popen] = []
        shutil.rmtree(work, ignore_errors=True)
        work.mkdir(parents=True)
        self.url = f"https://127.0.0.1:{base_port + 2}"
        self.kubeconfig = work / "kubeconfig"

    def _spawn(self, name: str, *args: str):
        log = open(self.work / f"{name}.log", "wb")  # noqa: SIM115
        self.procs.append(subprocess.Popen(args, stdout=log, stderr=log))

    def start(self):
        w, token = self.work, "lab-token"
        (w / "tokens.csv").write_text(f"{token},admin,admin,system:masters\n")
        subprocess.run(["openssl", "genrsa", "-out", w / "sa.key", "2048"], check=True, capture_output=True)
        etcd = f"http://127.0.0.1:{self.base}"
        self._spawn("etcd", str(self.bin / "etcd"), "--data-dir", str(w / "etcd"), "--listen-client-urls", etcd,
                    "--advertise-client-urls", etcd, "--listen-peer-urls", f"http://127.0.0.1:{self.base + 1}",
                    "--unsafe-no-fsync")
        self._spawn("apiserver", str(self.bin / "kube-apiserver"), "--etcd-servers", etcd,
                    "--secure-port", str(self.base + 2), "--bind-address", "127.0.0.1", "--cert-dir", str(w / "certs"),
                    "--token-auth-file", str(w / "tokens.csv"), "--service-account-key-file", str(w / "sa.key"),
                    "--service-account-signing-key-file", str(w / "sa.key"),
                    "--service-account-issuer", "https://lab.local", "--service-cluster-ip-range", "10.96.0.0/16",
                    "--disable-admission-plugins", "ServiceAccount,TaintNodesByCondition")
        self.kubeconfig.write_text(json.dumps({
            "apiVersion": "v1", "kind": "Config", "current-context": "lab",
            "clusters": [{"name": "lab", "cluster": {"server": self.url,
                                                     "certificate-authority": str(w / "certs/apiserver.crt")}}],
            "users": [{"name": "lab", "user": {"token": token}}],
            "contexts": [{"name": "lab", "context": {"cluster": "lab", "user": "lab"}}]}))
        wait_for(lambda: self._ok("/readyz"), 60, "apiserver did not start")
        self._spawn("kcm", str(self.kcm), "--kubeconfig", str(self.kubeconfig), "--controllers", "disruption-controller",
                    "--leader-elect=false", "--secure-port", "0")

    def _ok(self, path: str) -> bool:
        try:
            return self.call("GET", path, raw=True)[0] == 200
        except (OSError, urllib.error.URLError):
            return False

    def call(self, method: str, path: str, body=None, raw=False, kind="application/json"):
        import ssl
        ctx = ssl.create_default_context(cafile=str(self.work / "certs/apiserver.crt"))
        req = urllib.request.Request(self.url + path, method=method, data=json.dumps(body).encode() if body else None,
                                     headers={"Authorization": "Bearer lab-token", "Content-Type": kind})
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), urllib.request.HTTPSHandler(context=ctx))
        try:
            with opener.open(req, timeout=10) as r:
                text = r.read().decode()
                return r.status, text if raw else json.loads(text)
        except urllib.error.HTTPError as e:
            text = e.read().decode()
            return e.code, text if raw else json.loads(text)

    def must(self, method: str, path: str, body=None, **kw):
        code, out = self.call(method, path, body, **kw)
        if code >= 300:
            raise RuntimeError(f"{method} {path}: {code} {out}")
        return out

    def kubectl(self, *args: str) -> str:
        return subprocess.run([self.bin / "kubectl", "--kubeconfig", self.kubeconfig, *args],
                              capture_output=True, text=True, check=True).stdout

    def kill_all(self):
        for p in reversed(self.procs):
            p.kill()


def node(name: str, group: str, zone: str) -> dict:
    return {"apiVersion": "v1", "kind": "Node", "metadata": {"name": name, "labels": {
        "eks.amazonaws.com/nodegroup": group, "topology.kubernetes.io/zone": zone,
        "node.kubernetes.io/instance-type": "r6i.2xlarge", "kubernetes.io/hostname": name}}}


def statefulset(n: int) -> dict:
    return {"apiVersion": "apps/v1", "kind": "StatefulSet", "metadata": {"name": "kafka", "namespace": "kafka"},
            "spec": {"replicas": n, "serviceName": "kafka", "selector": {"matchLabels": {"app": "kafka"}},
                     "template": pod_template(),
                     "volumeClaimTemplates": [{"metadata": {"name": "data"}, "spec": {
                         "accessModes": ["ReadWriteOnce"], "storageClassName": "gp3",
                         "resources": {"requests": {"storage": "2000Gi"}}}}]}}


def pod_template() -> dict:
    return {"metadata": {"labels": {"app": "kafka"}}, "spec": {
        "terminationGracePeriodSeconds": 120,
        "containers": [{"name": "kafka", "image": "apache/kafka:4.1.0", "ports": [{"containerPort": 9092}],
                        "readinessProbe": {"tcpSocket": {"port": 9092}},
                        "volumeMounts": [{"name": "data", "mountPath": "/var/lib/kafka"}]}]}}


def pod(i: int, node_name: str, owner_uid: str) -> dict:
    t = pod_template()
    labels = {**t["metadata"]["labels"], "apps.kubernetes.io/pod-index": str(i), "statefulset.kubernetes.io/pod-name": f"kafka-{i}"}
    return {"apiVersion": "v1", "kind": "Pod", "metadata": {
        "name": f"kafka-{i}", "namespace": "kafka", "labels": labels,
        "ownerReferences": [{"apiVersion": "apps/v1", "kind": "StatefulSet", "name": "kafka", "uid": owner_uid,
                             "controller": True}]},
        "spec": {**t["spec"], "nodeName": node_name,
                 "volumes": [{"name": "data", "persistentVolumeClaim": {"claimName": f"data-kafka-{i}"}}]}}


READY = {"status": {"phase": "Running", "conditions": [{"type": "Ready", "status": "True"}]}}


def budget(n: int = 1) -> dict:
    return {"apiVersion": "policy/v1", "kind": "PodDisruptionBudget", "metadata": {"name": "kafka", "namespace": "kafka"},
            "spec": {"maxUnavailable": n, "selector": {"matchLabels": {"app": "kafka"}}}}


def volume(i: int, zone: str) -> tuple[dict, dict]:
    name = f"pvc-kafka-{i}"
    return (
        {"apiVersion": "v1", "kind": "PersistentVolume", "metadata": {"name": name}, "spec": {
            "capacity": {"storage": "2000Gi"}, "accessModes": ["ReadWriteOnce"], "storageClassName": "gp3",
            "csi": {"driver": "ebs.csi.aws.com", "volumeHandle": f"vol-0{i:016x}", "fsType": "ext4"},
            "claimRef": {"kind": "PersistentVolumeClaim", "namespace": "kafka", "name": f"data-kafka-{i}"},
            "nodeAffinity": {"required": {"nodeSelectorTerms": [{"matchExpressions": [
                {"key": "topology.kubernetes.io/zone", "operator": "In", "values": [zone]}]}]}}}},
        {"apiVersion": "v1", "kind": "PersistentVolumeClaim",
         "metadata": {"name": f"data-kafka-{i}", "namespace": "kafka"},
         "spec": {"accessModes": ["ReadWriteOnce"], "storageClassName": "gp3", "volumeName": name,
                  "resources": {"requests": {"storage": "2000Gi"}}}})


def fill(kube: Kube, nodes: dict[int, str], groups: dict[int, str]) -> str:
    """Creates nodes, volumes, pods and the budget. Returns the StatefulSet's uid, which owns the pods."""
    kube.must("POST", "/api/v1/namespaces", {"apiVersion": "v1", "kind": "Namespace", "metadata": {"name": "kafka"}})
    uid = kube.must("POST", "/apis/apps/v1/namespaces/kafka/statefulsets", statefulset(len(nodes)))["metadata"]["uid"]
    for i, name in nodes.items():
        zone = ZONES[i % 3]
        kube.must("POST", "/api/v1/nodes", node(name, groups[i], zone))
        pv, pvc = volume(i, zone)
        kube.must("POST", "/api/v1/persistentvolumes", pv)
        kube.must("POST", "/api/v1/namespaces/kafka/persistentvolumeclaims", pvc)
        create_pod(kube, i, name, uid, ready=True)
    kube.must("POST", "/apis/policy/v1/namespaces/kafka/poddisruptionbudgets", budget())
    return uid


def create_pod(kube: Kube, i: int, node_name: str, uid: str, ready: bool):
    kube.must("POST", "/api/v1/namespaces/kafka/pods", pod(i, node_name, uid))
    if ready:
        mark_ready(kube, i)


def mark_ready(kube: Kube, i: int):
    kube.must("PATCH", f"/api/v1/namespaces/kafka/pods/kafka-{i}/status", READY, kind="application/merge-patch+json")
