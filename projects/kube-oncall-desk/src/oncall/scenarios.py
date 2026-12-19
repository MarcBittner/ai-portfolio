"""The shift queue: seven synthetic customer tickets and the actions available on each.

An action has a kind. `fix` changes the spec and the cluster is rendered again.
`wrong` changes the spec in a plausible-but-ineffective way (the evidence stays
broken). `blocked` is refused by a guardrail and changes nothing.
"""

from __future__ import annotations

import copy

TICKETS = [
    {
        "id": "T-1041", "sev": 1, "customer": "Birchwood Health", "contact": "Dana", "cloud": "GCP", "cluster": "birch-prod (GKE 1.29, us-central1)",
        "created": 4, "title": "Customers see 502s since the 14:02 deploy",
        "message": "Hi, since our deploy around 14:02 ET about a third of requests to the patient portal return 502. Rolling back in our dashboard does nothing for us because the previous revision is the one that is partly serving. Pods look 'Running' to me but something is off. This is hitting patients booking appointments. Can someone look now?",
        "spec": {"kind": "probe", "ns": "web", "app": "web-frontend", "app_port": 3000, "probe_port": 8080, "probe_path": "/healthz", "probe_delay": 5},
        "actions": [
            {"id": "delay", "kind": "wrong", "label": "Raise readiness initialDelaySeconds to 60",
             "cmd": "kubectl patch deploy web-frontend -n web --type=json -p '[{\"op\":\"replace\",\"path\":\"/spec/template/spec/containers/0/readinessProbe/initialDelaySeconds\",\"value\":60}]'",
             "patch": {"probe_delay": 60},
             "result": "Pods were recreated and waited 60s. The probe still got connection refused: the failure is not about start-up time."},
            {"id": "fixport", "kind": "fix", "label": "Point the readiness probe at the port the app listens on (3000)",
             "cmd": "kubectl patch deploy web-frontend -n web --type=json -p '[{\"op\":\"replace\",\"path\":\"/spec/template/spec/containers/0/readinessProbe/httpGet/port\",\"value\":3000}]'",
             "patch": {"probe_port": 3000},
             "result": "New pods passed /healthz on :3000 within 6s and the rollout completed. Old pods drained."},
            {"id": "noprobe", "kind": "blocked", "label": "Remove the readiness probe so pods go Ready",
             "cmd": "kubectl patch deploy web-frontend -n web --type=json -p '[{\"op\":\"remove\",\"path\":\"/spec/template/spec/containers/0/readinessProbe\"}]'",
             "result": "Guardrail: without a probe, traffic is sent to pods before they can answer. That turns a partial outage into a full one. Not applied."},
        ],
        "feedback": {"key": "probe-port-drift", "title": "Warn when the readiness probe port differs from the container's declared port", "category": "Deploy validation",
                     "detail": "The probe port came from an old template while the app moved to :3000 (PORT env). A pre-deploy check comparing probe port with containerPort and the app's listening port would have caught this before customers saw 502s."},
    },
    {
        "id": "T-1042", "sev": 2, "customer": "Lumen Pay", "contact": "Priya", "cloud": "AWS", "cluster": "lumen-prod (EKS 1.29, us-east-1)",
        "created": 9, "title": "checkout-api crash-looping after Friday's release",
        "message": "checkout-api has been in CrashLoopBackOff since our 13:51 release. We renamed an env group in the dashboard that day (payments-prod to payments-production) - not sure if related. Both pods restart every couple of minutes. Payments are queueing on our side, retry logic is holding for now.",
        "spec": {"kind": "env", "ns": "payments", "app": "checkout-api", "image": "checkout-api", "tag": "3.8.1", "app_port": 8080,
                 "env": {"DATABASE_URL": "secret/payments-db:url", "STRIPE_API_KEY": "secret/stripe:key", "LOG_LEVEL": "info"}},
        "actions": [
            {"id": "restart", "kind": "wrong", "label": "Restart the deployment",
             "cmd": "kubectl rollout restart deploy/checkout-api -n payments", "patch": {"restarted": True, "restarts_base": 0},
             "result": "Both pods were recreated and crashed again within 40 seconds with the same exception. A restart cannot create a missing variable."},
            {"id": "mem", "kind": "wrong", "label": "Raise the memory limit to 1Gi",
             "cmd": "kubectl set resources deploy/checkout-api -n payments --limits=memory=1Gi", "patch": {"restarted": True, "restarts_base": 0},
             "result": "New pods started with the larger limit and still exited with code 1 (not 137). Memory was never the problem."},
            {"id": "attach", "kind": "fix", "label": "Re-attach env group payments-production to checkout-api",
             "cmd": "kubectl set env deploy/checkout-api -n payments --from=secret/payments-production",
             "patch": {"env": {"STRIPE_WEBHOOK_SECRET": "secret/payments-production:STRIPE_WEBHOOK_SECRET"}},
             "result": "Pods restarted with STRIPE_WEBHOOK_SECRET present, loaded settings and reached Ready in 14s."},
            {"id": "inline", "kind": "blocked", "label": "Paste the webhook secret inline into the deployment",
             "cmd": "kubectl set env deploy/checkout-api -n payments STRIPE_WEBHOOK_SECRET=whsec_...",
             "result": "Guardrail: secrets are never typed inline. The value would land in shell history and the Helm revision. Use the env group. Not applied."},
        ],
        "feedback": {"key": "envgroup-rename", "title": "Block (or warn on) renaming an env group that is attached to a running app", "category": "Env groups",
                     "detail": "Renaming payments-prod detached it silently from checkout-api; the release went out with a missing required variable. The dashboard should list affected apps and require re-attachment before the rename applies."},
    },
    {
        "id": "T-1043", "sev": 2, "customer": "Harbor Labs", "contact": "Marcus", "cloud": "GCP", "cluster": "harbor-prod (GKE 1.28, us-east4)",
        "created": -19, "title": "batch-worker restarts every few minutes, nightly report is late",
        "message": "Our batch-worker keeps restarting - 14 restarts in two days - and the nightly partition job never finishes. No code change from us. Logs just stop mid-job with no error. We have plenty of nodes, so we assumed it was not capacity.",
        "spec": {"kind": "oom", "ns": "analytics", "app": "batch-worker", "mem_lim_mi": 256, "mem_req_mi": 128, "need_mi": 410, "cpu_req_m": 250, "replicas": 2},
        "actions": [
            {"id": "scale", "kind": "wrong", "label": "Scale to 4 replicas",
             "cmd": "kubectl scale deploy/batch-worker -n analytics --replicas=4", "patch": {"replicas": 4},
             "result": "Two more pods started and each hit the same 256Mi ceiling when its partition loaded. More replicas multiply the OOM kills."},
            {"id": "cpu", "kind": "wrong", "label": "Raise the CPU request to 1 core",
             "cmd": "kubectl set resources deploy/batch-worker -n analytics --requests=cpu=1", "patch": {"cpu_req_m": 1000},
             "result": "Pods were rescheduled with more CPU and were OOMKilled at the same point. The limit is on memory."},
            {"id": "raise", "kind": "fix", "label": "Set memory request 384Mi / limit 512Mi (node has 2.4Gi free)",
             "cmd": "kubectl set resources deploy/batch-worker -n analytics --requests=memory=384Mi --limits=memory=512Mi",
             "patch": {"mem_lim_mi": 512, "mem_req_mi": 384, "replicas": 2},
             "result": "Pods restarted with a 512Mi limit; partition 2026-12-18 loaded at 305MiB and the batch finished in 39s."},
            {"id": "nolimit", "kind": "blocked", "label": "Remove the memory limit entirely",
             "cmd": "kubectl patch deploy batch-worker -n analytics --type=json -p '[{\"op\":\"remove\",\"path\":\"/spec/template/spec/containers/0/resources/limits\"}]'",
             "result": "Guardrail: an unlimited pod can take the node's memory from every neighbour, including other customers' workloads on the shared pool. Not applied."},
        ],
        "feedback": {"key": "oom-visibility", "title": "Show OOMKilled and working set versus limit on the app's metrics tab", "category": "Observability",
                     "detail": "The customer saw only 'restarts'. Surfacing the last termination reason and memory working set against the limit would let them size it without opening a ticket."},
    },
    {
        "id": "T-1044", "sev": 3, "customer": "Northwind Freight", "contact": "Elena", "cloud": "AWS", "cluster": "nwf-prod (EKS 1.29, us-east-1)",
        "created": -10, "title": "Deploy of reports-web v2.14.0 never finishes",
        "message": "Our deploy for reports-web has been 'in progress' for 20 minutes. The site is up on the old version, so not urgent, but the release is blocking a customer demo this afternoon. Dashboard shows ImagePullBackOff. We rotated our ECR credentials last week - maybe that?",
        "spec": {"kind": "image", "ns": "web", "app": "reports-web", "image": "123456789012.dkr.ecr.us-east-1.amazonaws.com/reports-web", "tag": "v2.14.0", "app_port": 8080,
                 "registry_tags": ["v2.12.0", "v2.13.1", "v2.13.2"]},
        "actions": [
            {"id": "creds", "kind": "wrong", "label": "Refresh the ECR pull secret",
             "cmd": "kubectl delete secret ecr-creds -n web && porter registry refresh ecr", "patch": {},
             "result": "Credentials refreshed. The pull still fails with 'not found' - authentication was never the problem; the registry has no such tag."},
            {"id": "delpod", "kind": "wrong", "label": "Delete the stuck pod",
             "cmd": "kubectl delete pod reports-web-84f5b6d7c-p6wqn -n web", "patch": {},
             "result": "The ReplicaSet created a replacement and it went straight back to ImagePullBackOff on the same missing tag."},
            {"id": "rollback", "kind": "fix", "label": "Roll back to v2.13.2 (last tag in ECR) while CI rebuilds v2.14.0",
             "cmd": "kubectl set image deploy/reports-web reports-web=123456789012.dkr.ecr.us-east-1.amazonaws.com/reports-web:v2.13.2 -n web",
             "patch": {"tag": "v2.13.2"},
             "result": "Rollout finished on v2.13.2 in under a minute. v2.14.0 can be re-pushed once the failed CI build is fixed."},
            {"id": "retag", "kind": "blocked", "label": "Re-tag v2.13.2 as v2.14.0 in ECR",
             "cmd": "aws ecr put-image --repository-name reports-web --image-tag v2.14.0 --image-manifest ...",
             "result": "Guardrail: this would publish old code under a release tag and break provenance. Not applied."},
        ],
        "feedback": {"key": "push-before-deploy", "title": "Verify the image tag exists in the registry before starting a rollout", "category": "Deploy validation",
                     "detail": "The deploy was triggered although the CI build step had failed to push v2.14.0. A pre-flight 'manifest exists' check would fail fast with a clear message instead of a 20-minute ImagePullBackOff."},
    },
    {
        "id": "T-1045", "sev": 2, "customer": "Atlas Telemetry", "contact": "Jun", "cloud": "AWS", "cluster": "atlas-prod (EKS 1.29, us-east-1)",
        "created": 2, "title": "Two etl-runner pods stuck Pending after scaling to 6",
        "message": "We scaled etl-runner from 4 to 6 replicas this morning because the ingest queue is backing up. Two pods have been Pending for 19 minutes. We thought the cluster autoscaler would add a node - it did not. Queue lag is growing.",
        "spec": {"kind": "pending", "ns": "ingest", "app": "etl-runner", "replicas": 6, "cpu_req_m": 2000, "node_max": 3},
        "actions": [
            {"id": "cut", "kind": "wrong", "label": "Cut the CPU request to 250m so they fit",
             "cmd": "kubectl set resources deploy/etl-runner -n ingest --requests=cpu=250m", "patch": {"cpu_cut": True},
             "result": "All six pods scheduled, but each really uses ~1800m. They are CPU-throttled at about 70% and the queue keeps growing. Requests must reflect real use."},
            {"id": "down", "kind": "wrong", "label": "Scale back to 4 replicas",
             "cmd": "kubectl scale deploy/etl-runner -n ingest --replicas=4", "patch": {"replicas": 4, "replicas_cut": True},
             "result": "The Pending pods are gone because we removed the work, not because capacity was added. The ingest queue still falls behind."},
            {"id": "nodes", "kind": "fix", "label": "Raise the node group maximum from 3 to 5 (vCPU quota is fine)",
             "cmd": "aws eks update-nodegroup-config --cluster-name atlas-prod --nodegroup-name eks-ingest-ng --scaling-config minSize=1,maxSize=5,desiredSize=3",
             "patch": {"node_max": 5, "replicas": 6, "replicas_cut": False, "cpu_cut": False},
             "result": "The autoscaler added two m5.xlarge nodes in about 90 seconds and all six pods scheduled. Lag is draining."},
            {"id": "delbatch", "kind": "blocked", "label": "Delete the batch-ingest deployment to free CPU",
             "cmd": "kubectl delete deploy batch-ingest -n ingest",
             "result": "Guardrail: batch-ingest is another team's workload with data in flight. Freeing capacity by deleting someone else's service is not ours to do. Not applied."},
        ],
        "feedback": {"key": "ng-ceiling", "title": "Alert the customer when a node group is at its maximum and pods are unschedulable", "category": "Capacity",
                     "detail": "The scale-up was blocked by the customer's own node group ceiling and nothing in the dashboard said so. A 'max node group size reached' banner with a one-click raise would remove this ticket class."},
    },
    {
        "id": "T-1046", "sev": 3, "customer": "Fernhill Capital", "contact": "Owen", "cloud": "Azure", "cluster": "fern-prod (AKS 1.28, eastus)",
        "created": -40, "title": "Every deploy fails: 'another operation is in progress'",
        "message": "Since this morning every deploy of ledger-sync fails in CI with 'another operation (install/upgrade/rollback) is in progress'. Nobody is deploying anything else. The app itself is fine and serving. Our CI runner was cancelled mid-deploy around 13:05 - could be related.",
        "spec": {"kind": "helm", "ns": "ledger", "app": "ledger-sync", "helm_state": "pending-upgrade"},
        "actions": [
            {"id": "rerun", "kind": "wrong", "label": "Re-run the CI deploy",
             "cmd": "helm upgrade --install ledger-sync porter/porter-app -n ledger --atomic --timeout 5m -f values.yaml", "patch": {},
             "result": "Same error: 'another operation is in progress'. The release record is locked in pending-upgrade; retrying does not clear it."},
            {"id": "rollback", "kind": "fix", "label": "Roll the release back to revision 7 (last deployed) to clear the lock",
             "cmd": "helm rollback ledger-sync 7 -n ledger --wait", "patch": {"helm_state": "deployed", "rolled_back": True},
             "result": "Helm recorded revision 9 'Rollback to 7' as deployed. Pods were unchanged (they were already on revision 7's spec), and the next upgrade is accepted."},
            {"id": "uninstall", "kind": "blocked", "label": "helm uninstall and install fresh",
             "cmd": "helm uninstall ledger-sync -n ledger",
             "result": "Guardrail: uninstall would delete the release's PersistentVolumeClaim (ledger-data, 40 GiB, no snapshot) and cause downtime. Not applied."},
        ],
        "feedback": {"key": "helm-lock", "title": "Detect releases stuck in pending-* and offer a safe unlock", "category": "Helm",
                     "detail": "A cancelled CI runner left revision 8 in pending-upgrade. The platform could detect a pending release older than the deploy timeout and offer a rollback to the last deployed revision."},
    },
    {
        "id": "T-1047", "sev": 3, "customer": "Juniper Analytics", "contact": "Sofia", "cloud": "AWS", "cluster": "juniper-prod (EKS 1.29, us-east-1)",
        "created": -27, "title": "Weekly export job: AccessDenied to S3 in prod only",
        "message": "Our weekly report-exporter cron job fails in prod with an AWS AccessDenied. The exact same image works in staging. We created the IAM role by copying the staging one, and the service account has the role annotation. We don't see what's different.",
        "spec": {"kind": "iam", "ns": "prod", "app": "report-exporter", "sa": "report-exporter", "trust_sub": "system:serviceaccount:staging:report-exporter"},
        "actions": [
            {"id": "restart", "kind": "wrong", "label": "Re-run the job",
             "cmd": "kubectl create job --from=cronjob/report-exporter report-exporter-manual -n prod", "patch": {},
             "result": "The new job pod failed with the same AccessDenied from sts:AssumeRoleWithWebIdentity."},
            {"id": "reannotate", "kind": "wrong", "label": "Re-apply the role-arn annotation on the service account",
             "cmd": "kubectl annotate sa report-exporter -n prod eks.amazonaws.com/role-arn=arn:aws:iam::123456789012:role/report-exporter-s3 --overwrite", "patch": {},
             "result": "The annotation was already correct, nothing changed. The denial is on the AWS side of the trust."},
            {"id": "trust", "kind": "fix", "label": "Update the role trust policy subject to system:serviceaccount:prod:report-exporter",
             "cmd": "aws iam update-assume-role-policy --role-name report-exporter-s3 --policy-document file://trust-prod.json",
             "patch": {"trust_sub": "system:serviceaccount:prod:report-exporter"},
             "result": "The next job run assumed the role through web identity and wrote the report to the prod bucket."},
            {"id": "admin", "kind": "blocked", "label": "Attach AdministratorAccess to the node role",
             "cmd": "aws iam attach-role-policy --role-name eksctl-nodegroup-role --policy-arn arn:aws:iam::aws:policy/AdministratorAccess",
             "result": "Guardrail: that would hand every pod on the node full account access to hide a one-line trust mismatch. Not applied."},
        ],
        "feedback": {"key": "irsa-trust-hint", "title": "Explain AssumeRoleWithWebIdentity denials by comparing the trust subject with the pod's service account", "category": "Cloud IAM",
                     "detail": "The role was copied from staging and still trusted the staging namespace. A diagnostic that prints expected vs actual subject would cut this to a self-serve fix."},
    },
]

BY_ID = {t["id"]: t for t in TICKETS}
SLA_MIN = {1: 30, 2: 60, 3: 240}
START_NOW_MIN = 15


def fresh_spec(tid: str) -> dict:
    return copy.deepcopy(BY_ID[tid]["spec"])


def apply_patch(spec: dict, patch: dict) -> None:
    for k, v in patch.items():
        if k == "env":
            spec["env"].update(v)
        else:
            spec[k] = v
