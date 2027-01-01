"""Write the cluster folder for a choice, and render it with the real flux command."""

import os
import subprocess
import tempfile
import threading
from pathlib import Path

import yaml

# One flux process at a time keeps the container small.
_one = threading.Lock()


def cluster_kustomization(choice: dict, cloud: str) -> str:
    components = ["app"]
    if choice["queue"] == "nats":
        components.append("queue-nats")
    if choice["database"] == "cnpg":
        components.append("database-cnpg")
    if choice["signin"] == "keycloak":
        components.append("signin-keycloak")
    lines = ["apiVersion: kustomize.config.k8s.io/v1beta1", "kind: Kustomization", "components:"]
    lines += [f"  - ../../components/{name}" for name in components]
    lines.append(f"  - ../../overlays/{cloud}")
    return "\n".join(lines) + "\n"


def flux_build(repo: Path, cloud: str) -> list:
    command = [
        os.environ.get("FLUX", "flux"), "build", "kustomization", "intake",
        "--path", str(repo / "clusters" / cloud),
        "--kustomization-file", str(repo / "flux" / "app.yaml"),
        "--dry-run",
    ]
    with _one, tempfile.TemporaryDirectory() as home:
        env = {"HOME": home, "PATH": os.environ.get("PATH", ""), "KUBECONFIG": os.devnull, "GOMAXPROCS": "1"}
        done = subprocess.run(command, capture_output=True, text=True, timeout=60, env=env)
    if done.returncode != 0:
        raise RuntimeError(done.stderr.strip()[-500:])
    objects = []
    for document in yaml.safe_load_all(done.stdout):
        if not document:
            continue
        # Where kustomize read the object from is not part of the object.
        notes = document["metadata"].get("annotations", {})
        notes.pop("config.kubernetes.io/origin", None)
        if not notes:
            document["metadata"].pop("annotations", None)
        objects.append(document)
    return objects
