# vuln-platform-runbook-agent

A page fires on a vulnerability-management platform: the services that ingest scanner results, de-duplicate findings, search assets and sync remediation tickets, running on Kubernetes in AWS and GCP. This agent runs the on-call runbook: it gathers diagnostics, checks what changed in Git and Terraform, finds the root cause or says it cannot, and prepares remediation and rollback steps. A person approves each step.

**Live:** https://vuln-platform-runbook-agent.demo.tanglement.ai (synthetic data only)

## Try it (about 3 minutes)

1. Open the live page and click the first incident, "scan-ingest-worker: pods restarting after a memory-limit change". The alert card shows the error-budget burn and whether the rule says page or ticket.
2. Look at the evidence list. Secrets and email addresses are already replaced with `[redacted …]` markers. Nothing raw reaches the page or a model.
3. Click **Analyze (deterministic)**. The tool names the cause, blames the one Git change that explains it (the table shows why the two decoy changes were not blamed), and lists proposed steps.
4. Click **Ask the model to narrate**. A small shared model writes the summary. The page says which model tier answered. If the model cites an evidence line that does not exist, the answer is rejected and the deterministic text is shown with the reason.
5. Approve a proposed step: it is a dry run and lands in the audit trail. Then type `kubectl delete namespace prod` into the box under the steps: the gate blocks it.
6. Pick "TLS handshakes failing, no recent change": no change is blamed, because none caused it. Pick "brief latency blip": the tool declines to name a cause and says do not page.

## Why this fits a senior SRE role on an AI-assisted operations team

- It turns a runbook into an agentic workflow: gather diagnostics, check configuration changes, identify the likely root cause, prepare remediation.
- It uses AI the way production work needs: the model reads redacted evidence only, its claims must cite real evidence lines, and its commands pass an allow-list before a named human approves them.
- Every remediation has a rollback path (`git revert`, ArgoCD resync), riskier changes such as `terraform apply` need a second approver, and every decision lands in an audit trail.
- The incident timeline and postmortem draft are written from computed facts, so follow-up actions are ready when the page closes.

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

- Python 3.11, FastAPI, one static page. In-memory audit log, no database. Container: non-root, `$PORT`, `GET /health`, 256 MB.
- `scenarios.py`: 12 synthetic incidents (6 failure types x 2) shaped like the services of a vulnerability-management platform (scan ingest, finding de-duplication, asset inventory and search, ticket sync) on EKS and GKE: ArgoCD-synced Helm values, Terraform node-pool changes, NetworkPolicy, image rollouts, certificate expiry, an inconclusive blip. Each carries decoy changes and a ground-truth label used only by tests and eval.
- `redact.py`: JWTs, cloud keys, `token=`/`password=` pairs and emails removed before any display or model call.
- `analyze.py`: regex signals per cause; ties and no-signal cases abstain; change correlation requires window (60 min before alert), same cluster and a change kind that matches the signal; SLO burn and severity (page at 14.4x on 1h and 5m, or 6x on 6h and 30m); proposals; postmortem.
- `llm.py`: shared LLM gateway client (`LLM_GATEWAY_URL`), prompt limited to redacted evidence, citation check against evidence ids, `CMD:` lines checked by `actions.py`. Gateway down or answer invalid: deterministic text with the reason shown.
- `actions.py`: allow-list of read, rollback and revert verbs; deny-list of destructive verbs and shell metacharacters; `terraform apply` requires a second named approver; every decision is audited. Instruction-like text inside a log line ("ignore previous instructions…", present in one sample incident) cannot cause an action, because commands only come from the runbook table or an allow-listed model line after human approval.
- `evaluate.py`: cause accuracy, culprit accuracy, decoys blamed, per failure class; `--check` fails below `baseline.json`. The corpus is templated, so 100% shows the pipeline holds its contract, not that it generalises to real clusters.
- Not implemented: reading a live cluster, Prometheus or Terraform state. Evidence is a fixed sample.
