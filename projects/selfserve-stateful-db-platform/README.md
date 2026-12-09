# selfserve-stateful-db-platform

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

A product team asks for a database cluster in plain English. A language model reads the request, tested code decides whether the platform allows it, the GitOps files are generated, and the rollout goes one replica at a time under load, stopping itself if latency breaks the limit. The point is self-service that a platform team can trust: nobody files a ticket, and nobody can talk the model into an unsafe cluster.

**Live:** https://selfserve-stateful-db-platform.demo.tanglement.ai. Teams, requests and latencies are invented and the apply is simulated.

## Try it in three minutes

1. The page opens with **1. Production analytics** filled in. Press **Propose a cluster**. The table shows each field, whether it came from your words, the model or a default, and which model tier answered. Below it: *ALLOWED*, the monthly estimate, and the Terraform variables, Helm values and Argo CD application.
2. Type a name in **approver** and press **Approve and roll out**. Six replicas are replaced one at a time; p99 latency stays under the dashed limit.
3. In **Inject**, choose *new values set a 6 GiB memory limit* and roll out again. The first replica is killed for running out of memory, the gate halts at 0 of 6 and rolls back. The cause is matched from the events; **Explain to the team** has the model put it in plain words.
4. Press **2. A risky ask**, then **Propose a cluster**. It is *BLOCKED*: open to the internet, a single copy in production, not enough capacity. **Apply the suggested fixes** produces an allowed plan.
5. Press **3. A vague ask** to see the model and the defaults fill gaps, each marked for you to confirm.
6. Press **Run the eval** to see how often the rule-based reader gets a field right, including the ones it misses.

## Why it is built this way

- What your words state always beats the model. The model only fills gaps, and it can never make a cluster public.
- Allow or block, cost, capacity and the rollout gate are ordinary code with tests.
- Production needs a named approver, and the approval is tied to a hash of the exact files reviewed.
- If the model is unavailable the demo still works on the rules, and says so on the page.

## Run it

```bash
pip install -e ".[dev]"
uvicorn dbplatform.api:app --port 8080
pytest -q && python -m dbplatform.evaluate
```

## Technical details

| Part | File |
|---|---|
| Request reader and model merge | `src/dbplatform/spec.py` |
| Guardrails, capacity, cost | `src/dbplatform/policy.py` |
| Terraform variables, Helm values, Argo CD application | `src/dbplatform/render.py` |
| Rolling rollout, p99 gate, event signatures | `src/dbplatform/rollout.py` |
| Model calls (JSON extraction, explanation) | `src/dbplatform/llm.py` |
| Helm chart | `deploy/chart` |
| Terraform module (EKS node group, node IAM role, backup bucket) | `deploy/terraform` |

- Model calls go to a shared OpenAI-compatible gateway (`LLM_GATEWAY_URL`). Replies are validated field by field; an explanation that states a number not in the facts is replaced by a template.
- The chart is one StatefulSet per shard with `OnDelete` updates (so the rollout controls the order), zone spread, a PodDisruptionBudget of one and a headless in-cluster service. It refuses to render a public service.
- The Terraform module is AWS only. For GCP and Azure the demo emits the variables and Helm values but there is no module here.
- The latency curve is a simple queueing formula with injected penalties, not a benchmark. Capacity and prices are round planning figures.
- Not included: a live cluster, remote state, secrets management, backup and restore jobs, and resharding. The audit trail is kept in memory.
- The eval covers the offline reader on ten hand-written requests. It does not score the model.
