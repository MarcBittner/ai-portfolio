"""Replay the engine's predictions through a real Kubernetes API server and scheduler.

Two things must hold: no critical workload ends with fewer pods than the engine warned of, and a shortfall
the engine reports really happens when that workload's pods arrive last.

Not part of the normal test run: it needs etcd, kube-apiserver and kube-scheduler in one folder.

    cd web && npx esbuild scripts/scenarios.ts --bundle --platform=node --format=cjs --outfile=dist/scenarios.cjs
    node dist/scenarios.cjs > /tmp/scenarios.json
    python ../tests/real_scheduler.py <folder with the binaries> /tmp/scenarios.json [shard/shards]
"""

import json
import ssl
import subprocess
import sys
import tempfile
import time
from collections import Counter
from datetime import UTC, datetime, timedelta
from pathlib import Path

import httpx
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa

SHARD, SHARDS = (int(x) for x in (sys.argv[3] if len(sys.argv) > 3 else "0/1").split("/"))
ETCD, PEER, API = (port + 10 * SHARD for port in (12379, 12380, 16443))
URL = f"https://localhost:{API}"


def start(bins: Path, work: Path, procs: list[subprocess.Popen]) -> None:
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    name = x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME, "localhost")])
    now = datetime.now(UTC)
    cert = (
        x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(key.public_key())
        .serial_number(1).not_valid_before(now - timedelta(hours=1)).not_valid_after(now + timedelta(days=1))
        .add_extension(x509.SubjectAlternativeName([x509.DNSName("localhost")]), False)
        .add_extension(x509.BasicConstraints(ca=True, path_length=None), True)
        .sign(key, hashes.SHA256())
    )
    (work / "tls.crt").write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    pem = key.private_bytes(
        serialization.Encoding.PEM, serialization.PrivateFormat.TraditionalOpenSSL, serialization.NoEncryption()
    )
    (work / "tls.key").write_bytes(pem)
    (work / "tokens.csv").write_text("local-test,admin,admin,system:masters\n")

    def run(name, *args):
        with open(work / f"{name}.log", "w") as log:
            procs.append(subprocess.Popen([bins / name, *args], stdout=log, stderr=log))

    run("etcd", f"--data-dir={work}/etcd", "--unsafe-no-fsync", f"--listen-client-urls=http://127.0.0.1:{ETCD}",
        f"--advertise-client-urls=http://127.0.0.1:{ETCD}", f"--listen-peer-urls=http://127.0.0.1:{PEER}")
    run("kube-apiserver", f"--etcd-servers=http://127.0.0.1:{ETCD}", "--bind-address=127.0.0.1", f"--secure-port={API}",
        f"--tls-cert-file={work}/tls.crt", f"--tls-private-key-file={work}/tls.key", f"--token-auth-file={work}/tokens.csv", "--authorization-mode=AlwaysAllow",
        "--service-account-issuer=https://local.test", f"--service-account-key-file={work}/tls.key",
        f"--service-account-signing-key-file={work}/tls.key", "--service-cluster-ip-range=10.0.0.0/24",
        "--disable-admission-plugins=ServiceAccount,TaintNodesByCondition")
    problem = None
    for _ in range(50):
        try:
            if client(work).get("/readyz").status_code == 200:
                break
        except httpx.HTTPError as e:
            problem = e
        time.sleep(0.5)
    else:
        raise SystemExit(f"The API server did not answer: {problem}\n" + (work / "kube-apiserver.log").read_text()[-1500:])
    (work / "kubeconfig").write_text(json.dumps({
        "apiVersion": "v1", "kind": "Config", "current-context": "c",
        "clusters": [{"name": "c", "cluster": {"server": URL, "certificate-authority": str(work / "tls.crt")}}],
        "users": [{"name": "u", "user": {"token": "local-test"}}],
        "contexts": [{"name": "c", "context": {"cluster": "c", "user": "u"}}],
    }))
    run("kube-scheduler", f"--kubeconfig={work}/kubeconfig", "--leader-elect=false", "--secure-port=0")


def client(work: Path) -> httpx.Client:
    context = ssl.create_default_context(cafile=str(work / "tls.crt"))
    return httpx.Client(
        base_url=URL, verify=context, headers={"Authorization": "Bearer local-test"}, timeout=30, trust_env=False
    )


def post(api: httpx.Client, path: str, body: dict) -> dict:
    r = api.post(path, json=body)
    if r.status_code not in (201, 409):
        raise SystemExit(f"{path}: {r.status_code} {r.text}")
    return r.json()


def add_pod(api: httpx.Client, p: dict) -> None:
    spec = {
        "terminationGracePeriodSeconds": 0,
        "containers": [{
            "name": "main", "image": "none",
            "resources": {"requests": {"cpu": f"{round(p['cpu'])}m", "memory": f"{round(p['mem'])}Mi"}},
        }],
        "nodeSelector": {**p["nodeSelector"], **({"topology.kubernetes.io/zone": p["zone"]} if p["zone"] else {})},
        "tolerations": p["tolerations"],
        "topologySpreadConstraints": p["spread"],
    }
    if p["priority"]:
        spec["priorityClassName"] = p["priority"]
    if p["node"]:
        spec["nodeName"] = p["node"]
    labels = {**p["labels"], "workload": p["workload"].replace("/", ".")}
    post(api, f"/api/v1/namespaces/{p['namespace']}/pods", {"metadata": {"name": p["name"], "labels": labels}, "spec": spec})


def settled(api: httpx.Client) -> Counter:
    """Wait until the scheduler has given a verdict on every pod and nothing moves any more."""
    last, since = None, time.time()
    for _ in range(300):
        pods = api.get("/api/v1/pods").json()["items"]
        view = sorted((p["metadata"]["name"], p["spec"].get("nodeName") or "") for p in pods)
        judged = all(p["spec"].get("nodeName") or p["status"].get("conditions") for p in pods)
        if view != last or not judged:
            last, since = view, time.time()
        elif time.time() - since > 2.5:
            break
        time.sleep(0.25)
    return Counter(p["metadata"]["labels"]["workload"].replace(".", "/") for p in pods if p["spec"].get("nodeName"))


def main() -> int:
    bins, scenarios = Path(sys.argv[1]), json.loads(Path(sys.argv[2]).read_text())[SHARD::SHARDS]
    wrong = 0
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        procs: list[subprocess.Popen] = []
        try:
            start(bins, work, procs)
            api = client(work)
            post(api, "/apis/scheduling.k8s.io/v1/priorityclasses", {"metadata": {"name": "member-facing"}, "value": 100000})
            for ns in {p["namespace"] for s in scenarios for p in s["pods"]}:
                post(api, "/api/v1/namespaces", {"metadata": {"name": ns}})
            for s in scenarios:
                for n in s["nodes"]:
                    size = {"cpu": f"{round(n['cpu'])}m", "memory": f"{round(n['mem'])}Mi", "pods": str(n["pods"])}
                    post(api, "/api/v1/nodes", {
                        "metadata": {"name": n["name"], "labels": n["labels"]}, "spec": {"taints": n["taints"]},
                        "status": {"capacity": size, "allocatable": size, "conditions": [{"type": "Ready", "status": "True"}]},
                    })
                for p in sorted(s["pods"], key=lambda p: p["node"] is None):
                    add_pod(api, p)
                real = settled(api)
                worse = {w: (n, real[w]) for w, n in s["fewest"].items() if real[w] < n}
                false_alarm = {w: (n, real[w]) for w, n in s["short"].items() if real[w] >= n}
                wrong += bool(worse or false_alarm)
                verdict = "WORSE" if worse else "FALSE ALARM" if false_alarm else "short, as warned" if s["short"] else "ok"
                print(f"{verdict:18}{s['name']}  {worse or false_alarm or ''}")
                for ns in {p["namespace"] for p in s["pods"]}:
                    api.delete(f"/api/v1/namespaces/{ns}/pods")
                api.delete("/api/v1/nodes")
                while api.get("/api/v1/pods").json()["items"] or api.get("/api/v1/nodes").json()["items"]:
                    time.sleep(0.2)
        finally:
            for p in reversed(procs):
                p.terminate()
                p.wait()
    print(f"{len(scenarios) - wrong} of {len(scenarios)} scenarios as predicted")
    return int(wrong > 0)


if __name__ == "__main__":
    raise SystemExit(main())
