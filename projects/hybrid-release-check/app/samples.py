"""Made-up release of a made-up service."""
import json

REPO = "registry.example.com/shop/orders-api"
NEW = "sha256:" + "9f2c4a7d1e0b" * 5 + "9f2c"
OLD = "sha256:" + "41aa08c3b7de" * 5 + "41aa"
COMMIT = "7c1e9b2a4f60d8e35b17c9a02d6f4e8b1a3c5d70"
HOSTS = "lin-app-01, lin-app-02, win-report-01, win-report-02"


def app(name, cluster, digest, sync="Synced", health="Healthy"):
    return {"metadata": {"name": name}, "spec": {"destination": {"name": cluster, "namespace": "orders"}},
            "status": {"sync": {"status": sync, "revision": COMMIT}, "health": {"status": health},
                       "resources": [{"kind": "Deployment", "name": "orders-api", "status": sync}],
                       "summary": {"images": [f"{REPO}@{digest}"]}}}


def row(host, failed=0, unreachable=0, ok=14, changed=3):
    return f"{host:<16}: ok={ok} changed={changed} unreachable={unreachable} failed={failed} skipped=2 rescued=0 ignored=0"


def job(*rows, errors=""):
    head = "PLAY [release orders agent] ***\n\nTASK [install service package] ***\n"
    return head + errors + "\nPLAY RECAP ***\n" + "\n".join(rows) + "\n"


def sample(label, note, apps, recap):
    return {"label": label, "note": note, "tested": f"{REPO}@{NEW}", "commit": COMMIT, "hosts": HOSTS,
            "argo": json.dumps(apps, indent=1), "recap": recap}


SAMPLES = {
    "green": sample(
        "Pipeline passed, release is not done",
        "One cluster still runs the old image, one Windows server failed and one was never run.",
        [app("orders-api-eks", "aws-eks-prod", NEW), app("orders-api-aks", "azure-aks-prod", OLD, "OutOfSync")],
        job(row("lin-app-01"), row("lin-app-02"), row("win-report-01", failed=1, ok=9, changed=1),
            errors='fatal: [win-report-01]: FAILED! => {"msg": "Service orders-agent did not start within 30 seconds"}\n')),
    "fixed": sample(
        "After the repair", "Both clusters run the tested image and all four servers finished.",
        [app("orders-api-eks", "aws-eks-prod", NEW), app("orders-api-aks", "azure-aks-prod", NEW)],
        job(*(row(h) for h in HOSTS.split(", ")))),
    "unhealthy": sample(
        "Synced but not healthy", "Argo CD says Synced, yet the pods do not become ready and a server is unreachable.",
        [app("orders-api-eks", "aws-eks-prod", NEW, health="Degraded"), app("orders-api-aks", "azure-aks-prod", NEW)],
        job(row("lin-app-01"), row("lin-app-02", unreachable=1, ok=0, changed=0), row("win-report-01"), row("win-report-02"),
            errors='fatal: [lin-app-02]: UNREACHABLE! => {"msg": "Failed to connect to the host via ssh"}\n')),
}
