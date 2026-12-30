import shlex

from .gate import workloads


def runbook(release, result):
    head = ["#!/usr/bin/env bash", f"# Release window {result['date']}: {result['verdict']}", "set -euo pipefail"]
    blocks = [f for f in result["findings"] if f["level"] == "block"]
    if blocks:
        lines = [shlex.quote(f"- {f['subject']}: {f['problem']}".replace("\n", " ")) for f in blocks]
        return "\n".join(head + [f"echo 'NO-GO: {len(blocks)} blocker(s). Nothing was changed.' >&2"]
                         + [f"echo {x} >&2" for x in lines] + ["exit 1", ""])
    loads = workloads(release["k8s"])
    rolled = [(f"{kind}/{name}", space) for kind, name, space, _ in loads]
    undo = [f"  kubectl -n {space} rollout undo {what} || true" for what, space in rolled]
    body = [
        "",
        "# Run from the release folder: tfplan is the saved plan that was checked.",
        "test -f tfplan && test -f manifests.yaml && test -f job.json",
        'kubectl config current-context; read -r -p "Right cluster? type yes: " ok; [ "$ok" = yes ]',
        "",
        "echo '1/3 infrastructure'",
        "terraform apply -input=false tfplan",
        "",
        "undo() {",
        "  echo 'Rolling the workloads back' >&2",
        *undo,
        "}",
        "echo '2/3 workloads'",
        "kubectl apply --dry-run=server -f manifests.yaml",
        "trap undo ERR",
        "kubectl apply -f manifests.yaml",
        *[f"kubectl -n {space} rollout status {what} --timeout=300s" for what, space in rolled],
        "",
        "echo '3/3 data job'",
        'databricks jobs reset --json "$(cat job.json)"  # job.json: {"job_id": ..., "new_settings": ...}',
        "trap - ERR",
        "echo 'Release done. Watch the dashboards for 30 minutes.'",
        "",
    ]
    return "\n".join(head + body)
