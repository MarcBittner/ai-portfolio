"""The Kubernetes objects one run would be scheduled as. Rendered for review, not applied here."""
from . import jail, sandbox


def render(run_id: str, tenant: str, kind: str) -> list[dict]:
    labels = {"app": "agent-run", "run": run_id, "tenant": tenant}
    limits = {"cpu": "1", "memory": f"{jail.LIMITS['memory_mb']}Mi", "ephemeral-storage": "256Mi"}
    job = {
        "apiVersion": "batch/v1", "kind": "Job",
        "metadata": {"name": f"run-{run_id}", "namespace": f"tenant-{tenant}", "labels": labels},
        "spec": {
            "backoffLimit": 3, "activeDeadlineSeconds": 900, "ttlSecondsAfterFinished": 600,
            "template": {"metadata": {"labels": labels}, "spec": {
                "runtimeClassName": "gvisor", "restartPolicy": "Never",
                "automountServiceAccountToken": False, "enableServiceLinks": False,
                "securityContext": {"runAsNonRoot": True, "runAsUser": 10001,
                                    "seccompProfile": {"type": "RuntimeDefault"}},
                "containers": [{
                    "name": "agent", "image": "agent-runner:pinned-digest",
                    "args": ["--run", run_id, "--kind", kind],
                    "resources": {"limits": limits, "requests": {"cpu": "250m", "memory": "128Mi"}},
                    "securityContext": {"allowPrivilegeEscalation": False, "readOnlyRootFilesystem": True,
                                        "capabilities": {"drop": ["ALL"]}},
                    "env": [{"name": "WALL_SECONDS", "value": str(sandbox.WALL_SECONDS)}],
                }]}}},
    }
    policy = {
        "apiVersion": "networking.k8s.io/v1", "kind": "NetworkPolicy",
        "metadata": {"name": f"run-{run_id}", "namespace": f"tenant-{tenant}"},
        "spec": {"podSelector": {"matchLabels": {"run": run_id}}, "policyTypes": ["Ingress", "Egress"],
                 "ingress": [],
                 "egress": [{"to": [{"namespaceSelector": {"matchLabels": {"role": "broker"}}}],
                             "ports": [{"protocol": "TCP", "port": 8443}]}]},
    }
    return [job, policy]
