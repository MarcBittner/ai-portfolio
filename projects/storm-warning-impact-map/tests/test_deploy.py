from pathlib import Path

import yaml

ROOT = Path(__file__).parents[1]


def test_manifests_agree_with_the_app():
    k8s = ROOT / "deploy" / "k8s"
    listed = yaml.safe_load((k8s / "kustomization.yaml").read_text())["resources"]
    docs = {doc["kind"]: doc for doc in (yaml.safe_load((k8s / f).read_text()) for f in listed)}
    box = docs["Deployment"]["spec"]["template"]["spec"]["containers"][0]
    assert box["readinessProbe"]["httpGet"]["path"] == "/health"
    assert docs["Service"]["spec"]["ports"][0]["targetPort"] == box["ports"][0]["containerPort"]
