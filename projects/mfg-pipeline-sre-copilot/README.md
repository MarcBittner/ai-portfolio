# mfg-pipeline-sre-copilot

An SLO alert fires on the Kubernetes platform that runs a manufacturing data pipeline: PLC data arrives over Kafka, is contextualized into a standard asset model, rolled up into OEE, and an agentic AI layer (LLM gateway, agent orchestrator) answers questions on top. Flux reconciles every change from Git and Terraform owns the node pools. This tool works out what changed, shows the evidence, and proposes the fix. A person approves each step.

**Live:** https://mfg-pipeline-sre-copilot.demo.tanglement.ai (synthetic data only)

## Try it (about 3 minutes)

1. Open the live page and click the first incident, "line-telemetry-ingest: pods restarting after a memory-limit change". The alert card shows the error-budget burn and whether the rule says page or ticket.
2. Look at the evidence list. Secrets and email addresses are already replaced with `[redacted …]` markers. Nothing raw reaches the page or a model.
3. Click **Analyze (deterministic)**. The tool names the cause, blames the one Git change that explains it (the table shows why the two decoy changes were not blamed), and lists proposed steps.
4. Click **Ask the model to narrate**. A small shared model writes the summary. The page says which model tier answered. If the model cites an evidence line that does not exist, the answer is rejected and the deterministic text is shown with the reason.
5. Approve a proposed step: it is a dry run and lands in the audit trail. Then type `kubectl delete namespace prod` into the box under the steps: the gate blocks it.
6. Pick "llm-gateway: TLS handshakes failing, no recent change": no change is blamed, because none caused it. Pick "brief latency blip": the tool declines to name a cause and says do not page.

## Why this fits a Staff SRE role on a manufacturing data platform

- It treats the agentic AI layer as production: the LLM gateway and agent orchestrator have SLOs, burn-rate alerts and runbooks like the Kafka ingest and OEE services beside them.
- The model is held to the same quality bar as infrastructure code: tested deterministic analysis, an offline eval with a regression gate in CI, citation checks, and an allow-list on every command it proposes.
- AI-assisted incident response that cuts toil without new risk: it finds the Git, Flux or Terraform change behind an alert, drafts the postmortem toward the systemic fix, and declines to page on a blip.
- The stack is the one the role names: Kubernetes, Flux GitOps, Helm, Terraform, Prometheus-style SLO burn rates, Postgres, Kafka, Python.

## Why it is built this way

- The model does not decide. Cause, blamed change, burn rate, severity and the postmortem draft are computed by tested code. The model only phrases a summary, and its citations and commands are checked.
- Responsible AI use is part of the flow: redact first, validate model output, keep a named human approver, log every decision.
- Changes are correlated by time window, cluster and kind of change, so a docs commit or an unrelated chart bump on another cluster is not blamed.
- Alerts follow the multiwindow burn-rate rule so a short blip does not page anyone.

## Run it

```bash
./run.sh setup && ./run.sh serve   # http://127.0.0.1:8040
./run.sh eval                      # offline regression gate
./run.sh test
```

## Technical details

- Variant of `k8s-gitops-incident-copilot` with Flux instead of ArgoCD and manufacturing pipeline services; that project keeps working unchanged.

- Python 3.11, FastAPI, one static page. In-memory audit log, no database. Container: non-root, `$PORT`, `GET /health`, 256 MB.
- `scenarios.py`: 12 synthetic incidents (6 failure types x 2) shaped like EKS and GKE: Flux-reconciled Helm values, Terraform node-pool changes, NetworkPolicy, image rollouts, certificate expiry, an inconclusive blip. Each carries decoy changes and a ground-truth label used only by tests and eval.
- `redact.py`: JWTs, cloud keys, `token=`/`password=` pairs and emails removed before any display or model call.
- `analyze.py`: regex signals per cause; ties and no-signal cases abstain; change correlation requires window (60 min before alert), same cluster and a change kind that matches the signal; SLO burn and severity (page at 14.4x on 1h and 5m, or 6x on 6h and 30m); proposals; postmortem.
- `llm.py`: shared LLM gateway client (`LLM_GATEWAY_URL`), prompt limited to redacted evidence, citation check against evidence ids, `CMD:` lines checked by `actions.py`. Gateway down or answer invalid: deterministic text with the reason shown.
- `actions.py`: allow-list of read, rollback and revert verbs; deny-list of destructive verbs and shell metacharacters; `terraform apply` requires a second named approver; every decision is audited. Instruction-like text inside a log line ("ignore previous instructions…", present in one sample incident) cannot cause an action, because commands only come from the runbook table or an allow-listed model line after human approval.
- `evaluate.py`: cause accuracy, culprit accuracy, decoys blamed, per failure class; `--check` fails below `baseline.json`. The corpus is templated, so 100% shows the pipeline holds its contract, not that it generalises to real clusters.
- Not implemented: reading a live cluster, Prometheus or Terraform state. Evidence is a fixed sample.
