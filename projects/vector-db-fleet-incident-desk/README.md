# vector-db-fleet-incident-desk

A burst of alerts hits a fleet of managed vector-database clusters on three clouds. This tool groups the alerts into the few incidents that actually exist, reads the logs, names the failing component, counts how many tenants are hurt, and drafts the root-cause write-up. A person approves each fix.

**Live:** https://vector-db-fleet-incident-desk.demo.tanglement.ai (synthetic data only)

## Try it (about 3 minutes)

1. Open the live page and click the first storm, "Regional object-store throttling, an etcd disk alarm and two flapping warnings". Above the table you see how 25 alerts collapse into 2 incidents plus 2 suppressed warnings. Grouping by cluster alone would have opened 8.
2. Click **Open** on the object-store incident. Five clusters in one cloud region are one incident, not five. The page shows the root component, the share of the fleet's tenants affected, and the error-budget burn with the paging rule's verdict.
3. Read the log templates. Hundreds of lines reduce to a few patterns; known-harmless ones are greyed out. Secrets and emails are already removed.
4. Click **Analyze (deterministic)**, then **Ask the model to narrate**. The page says which model tier answered. If the model cites an alert or log pattern that does not exist, its answer is rejected and the reason is shown.
5. Approve a proposed step. Etcd defrag, scaling and Terraform apply need a second named approver. Then type `kubectl delete namespace milvus` into the box: the gate blocks it.
6. Pick "A Helm rollout wave breaks four clusters": one incident, four clusters, and every cluster's upgrade is blamed while two unrelated changes are not. The queue backlog 40 minutes later stays a separate incident. Pick "Four flapping compaction warnings": nothing pages.
7. Scroll to the eval table: per failure type, were the alerts grouped exactly, the cause found, the root component named, the right change blamed.

## Why it is built this way

- **Code decides, the model narrates.** Grouping, root component, blast radius, burn rate and the RCA draft come from tested code. The model phrases a summary, and its citations and commands are checked.
- **Correlation uses how the system is wired.** Alerts join an incident when they hit the same cluster close together, or when the same shared failure (a regional object-store throttle, one Helm release) shows up on several clusters. Two causes in one region stay two incidents.
- **Fewer pages, not just fewer lines.** A lone warning with no known failure signature is suppressed with the reason shown. Two equally likely causes make the tool abstain instead of guessing.
- **Runbooks are gated.** Read and rollback verbs pass; deletes, drains, shell tricks and scale-to-zero are blocked; etcd defrag, scaling and Terraform apply need a second person; every decision is audited. An instruction hidden in a log line cannot cause an action.

## Run it

```bash
./run.sh setup && ./run.sh serve   # http://127.0.0.1:8041
./run.sh eval                      # offline regression gate
./run.sh test
```

## Technical details

- Python 3.11, FastAPI, one static page. In-memory audit log, no database. Container: non-root, `$PORT`, `GET /health`, 256 MB. Built from the incident-copilot gate, redaction and eval-gate code with a new fleet domain core.
- `scenarios.py`: a 19-cluster fleet (3,700 tenants, about 1,700 nodes; EKS, GKE, AKS) and 8 seeded alert storms with 17 labelled incidents and 7 flapping warnings. Failure types: regional object-store throttling, etcd space alarm, message-queue backlog, query-node OOM, index builds starved by a node-pool cut, bad Helm rollout wave, plus a conflicting-signature case. Each alert carries a ground-truth key used only by tests and eval.
- `analyze.py`: alerts are chained per cluster inside a 10-minute window; each local group is classified from its log lines by failure signatures (ties abstain); groups merge across clusters only for causes that are shared by construction (same cloud and region for object-store throttling, same release label for a rollout). Root component: alerting components with no alerting dependency (the frontier) are computed over the component graph, and the named root must be reachable from it. Log templates by masking digit-bearing tokens. Burn rates use the 14.4x/6x multiwindow rule over tenant-weighted error ratios. Blast radius is tenants, nodes and clusters against the fleet totals.
- `llm.py`: shared LLM gateway client (`LLM_GATEWAY_URL`), prompt limited to redacted alert and template lines, `[aN]`/`[tN]` citation check, `CMD:` lines checked by `actions.py` and restricted to this incident's clusters. Gateway down or answer invalid: deterministic text with the reason shown.
- `actions.py`: allow-list for `kubectl` read/rollout/scale (replicas of at least 1), `helm` history/status/rollback, `argocd`, `terraform`, `etcdctl` status/defrag/alarm; deny-list for destructive verbs and shell metacharacters; second approver for defrag, alarm disarm, compact, scale and apply.
- `evaluate.py`: pairwise grouping precision and recall, cause, root component and change accuracy per failure type, flapping warnings suppressed, real alerts wrongly suppressed; `--check` fails below `baseline.json`. The corpus is templated, so 100% shows the pipeline holds its contract, not that it generalises to real clusters.
- Not implemented: reading live Prometheus, Kubernetes or Terraform state, or a real vector database. Evidence is a fixed sample.
