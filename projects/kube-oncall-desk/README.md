# kube-oncall-desk

![On-call desk](docs/screenshot.png)

A simulated DevOps support on-call shift. Seven synthetic customer tickets, each backed by a simulated Kubernetes cluster on AWS (EKS), GCP (GKE) or Azure (AKS). You read the evidence with a read-only `kubectl` / `helm` / `aws` console, run a rule-based triage, try fixes (some work, some do not, some are refused by a guardrail), write the customer reply against a checklist, relay product feedback and hand the shift over.

Built for the Porter DevOps Support Engineer posting: Kubernetes, Helm and Docker troubleshooting with minimal downtime, advice across AWS/GCP/Azure, clear communication with technical users, relaying feedback, on call in Eastern time. Independent portfolio project, not affiliated with Porter. All data is synthetic and nothing is sent anywhere.

**Live:** https://kube-oncall-desk.demo.tanglement.ai (open it, press "Start the 2-minute guided walk").

## The seven tickets

| Ticket | Cloud | Symptom | Cause the evidence shows |
|---|---|---|---|
| T-1041 sev 1 | GKE | 502s after a deploy | Readiness probe on :8080, app listens on :3000 |
| T-1042 sev 2 | EKS | CrashLoopBackOff | Env group renamed, `STRIPE_WEBHOOK_SECRET` missing (`KeyError` in previous logs) |
| T-1043 sev 2 | GKE | Restarts, logs stop mid-job | OOMKilled (exit 137) under a 256Mi limit; node headroom checked before raising |
| T-1044 sev 3 | EKS | Rollout stuck, ImagePullBackOff | Tag never pushed (NotFound, not an auth error) |
| T-1045 sev 2 | EKS | Pods Pending | Node group at max 3; autoscaler "max node group size reached"; vCPU quota has room |
| T-1046 sev 3 | AKS | "another operation is in progress" | Helm release locked in `pending-upgrade` after a cancelled CI run |
| T-1047 sev 3 | EKS | AccessDenied in prod only | IRSA role trust copied from staging (`sub` names the staging namespace) |

## Architecture

```
scenarios.py   ticket, spec, candidate actions (fix / wrong / blocked), feedback item
cluster.py     spec -> Snapshot: pods, events, logs, helm history, cloud readouts, kubectl-shaped sections
rules.py       ten rules over the Snapshot -> matched (with cited lines) or ruled out (with a reason)
state.py       per-visitor Session: simulated clock, SLA, reply checklist gate, feedback board, handoff
server.py      stdlib ThreadingHTTPServer: JSON API + one static page (no framework, no dependencies)
```

- **The cluster is a pure function of a small spec.** A fix mutates the spec and the cluster is rendered again, so a fix that misses the cause leaves the evidence unchanged and the desk says so.
- **Rules read the rendered output, never the spec.** They see what a person sees: pod table, events, previous-container logs, `describe`, `top`, Helm history, node-group, quota and IAM readouts. Each match returns the exact `(section, line)` pairs that fired it, which the UI highlights in the console.
- **Code decides, templates write.** There is no model call. The customer reply is a template filled with facts the matched rule extracted, then a six-point checklist (cause, change made, how to verify, prevention, length, tone) must pass before the reply can be approved.
- **Guardrails are first-class.** Inline secrets, removing memory limits or probes, deleting another team's workload, `helm uninstall` on a release with a volume and admin policies on a node role are refused with a reason; state does not change.
- **Time is simulated.** Triage, fixes and replies advance a shift clock; SLA targets (30 / 60 / 240 minutes for sev 1 / 2 / 3) are checked against it, and the handoff reports the ones that missed.

## Trade-offs

- No model in the loop: deterministic, offline, every claim cites a line. The cost is coverage (ten rules, seven scenarios). A model could improve the prose; it should not pick the root cause.
- Simulated clusters, not kind or k3s: runs in a 96 MB unprivileged container. The cost is fidelity; the evidence is written to match real tool output rather than captured from a cluster.
- Per-visitor state lives in memory (capped, expiring); a restart resets everyone. Nothing is persisted.
- Standard library only, so there is nothing to patch and the image is `python:3.11-slim` plus the source.

## Run and test

```bash
PYTHONPATH=src PORT=8080 python -m oncall.server     # http://localhost:8080
pip install -e ".[dev]" && ruff check src tests && pytest -q
```

Tests cover every ticket's diagnosis and cited lines, ruled-out reasons, variants the seven tickets do not show (registry auth, probe timeout, exit 137 without an event, generic crash), wrong fixes staying broken, guardrails changing nothing, the reply gate, the console's read-only rule, session isolation and the HTTP error paths.
