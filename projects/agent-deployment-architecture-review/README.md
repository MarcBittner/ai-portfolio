# agent-deployment-architecture-review

A production-readiness review for an agent deployment. Give it a customer's Helm values, cluster facts, call notes and a batch of agent traces. It scores the deployment against 20 checks, writes a remediation plan with an eval gate for every fix, generates a corrected values file, and refuses to call that file ready until a validator has passed it.

**Live:** https://agent-arch-review.demo.tanglement.ai (three fictional customers; nothing here is real customer data).

## Try this (about 3 minutes)

1. Open the page and press **1. Harborline**. A mostly sound deployment scores 80 of 100. The plan lists what is missing (no release eval gate, tool errors that fail without a retry), who owns each fix, and the gate that proves it fixed. Every risk names the value, trace span or call note it came from. The generated values file is marked READY only after the validator re-ran every check on the file itself.
2. Press **2. Ridgeview**. Score 24. The generated file is **BLOCKED** and withheld. Failing validation shows the diagnosis: the node pool sits in one zone, so a zone spread rule can never be met, with the Terraform change that fixes it. The call notes say conversations "start over", and the traces show `thread_not_found` errors on requests that landed on another replica: thread state is held in process memory. The plain-text API key in the values is flagged for rotation, and removed from the draft.
3. Press **3. Meridian**. A document-QA agent where a third of retrievals come back empty and backups were never restored. The values file becomes READY; the infrastructure items it cannot fix (backups, disaster recovery) stay in the plan and are not hidden.
4. Press **4. Show the eval**. 27 cases (3 customers and 24 generated variants), 70 seeded defects, precision and recall per check, the ready-or-blocked decision, and the regression gate.
5. Tick the optional box and press Analyze again to let a free hosted model word the executive summary. The page says which model answered, and says so when its wording was rejected.

## Why it is built this way

- **The code decides; the model phrases.** Scores, findings, readiness and the plan come from a tested rubric. A model only writes the two-sentence summary, and that is kept only if it states the computed score.
- **Nothing is "ready" without a validator pass.** The generated YAML is parsed back and checked again; a blocked draft is shown but labelled not ready.
- **Every finding has a source.** Values keys, infra facts, trace span ids or call-note ids.
- **The plan is a set of gates, not advice.** Each fix names how you will know it worked (a drain test, a restore drill, an error-rate threshold on replayed traces), and trace-derived failures become CI eval gates in the generated file.
- **Honest limits.** The eval measures the rubric against defects seeded into synthetic cases; it does not say how the rubric does on a real customer.

## Run locally

```bash
cd projects/agent-deployment-architecture-review
./run.sh setup
./run.sh demo      # three customers in the terminal
./run.sh serve     # http://127.0.0.1:8031
./run.sh test
./run.sh eval
```

## Technical details

- Python 3.11, FastAPI, pydantic, PyYAML; one static page, no build step; in-memory data, no database. Container: `Dockerfile`, serves on `$PORT`, `GET /health`, 384 MB (`oracle.conf`).
- `assess.py`: 20 weighted checks across infrastructure (zone spread, replicas, autoscaling, disruption budget, resources, probes, database HA, backups and restore test, disaster recovery region), security (secrets out of values, SSO and RBAC, TLS), observability and the agent itself (durable shared thread state, eval gate, prompt A/B, tool-error handling, loop rate, p95 latency, empty retrieval). Trace checks read span status, `handled`, `hits` and outcome; the ones that depend on the cluster (zone spread) check the values against the node pool facts.
- `plan.py`: `build_plan` orders failures by severity into owned tasks with an eval gate each; `remediate` patches the values (replicas, HPA, PDB, zone spread, resources, probes, TLS, secrets, OIDC only if the issuer is known, OpenTelemetry, Postgres checkpointer only if a Postgres exists, CI eval gates); `validate` runs the rubric on the YAML round-tripped through the parser. Artefact-scope failures block; infra-scope and process-scope failures stay in the plan, and a failing trace check blocks unless a CI gate for it is present.
- `evaluate.py`: 3 hand-labelled customers plus 24 variants made by seeding 1 to 3 defects into a clean deployment (fixed seed, so the report is identical every run). Labels come from the seeding, not the rubric. Gate: precision and recall at least 0.95, decision accuracy 1.0.
- `llm.py`: shared gateway client (`LLM_GATEWAY_URL`); offline when unset or on any error; the tier label is shown in the UI.
- Tests: `tests/` (rubric, plan, validator, API, model-output handling). CI: `projects-ci`.
