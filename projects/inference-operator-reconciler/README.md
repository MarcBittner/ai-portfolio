# inference-operator-reconciler

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

![A context-length overflow and its ranked, validated fixes](docs/screenshot.png)

Running a vLLM fleet means answering the same questions again and again. Will this model fit on that GPU, and how many tokens of KV cache are left? Which node can host a tensor-parallel group? Is the tenant over its GPU quota? A node just fell off the bus: what is still serving? This app is the control loop that answers them. You describe a service in plain English. It drafts an `InferenceService` spec, sizes it, schedules it onto a synthetic 52-GPU cluster, and says why when it cannot. Break the cluster on purpose and it diagnoses the failure and ranks validated fixes.

**Live:** https://inference-operator-reconciler.demo.tanglement.ai. All data is synthetic: three GPU pools (A100, H100, L40S, in cloud and on-premise shapes), four tenants with GPU quotas, and a few running services.

## Try this (about 3 minutes)

1. Open the live page. The first sample request is filled in: *serve a 70B model for the search team, 8k context, 20 concurrent users, 2 replicas*. Press **Draft the InferenceService**. A small model turns the text into a spec; the page says which model answered, or that its output was rejected and a rule-based parse was used.
2. Step 2 shows the dry run: tensor-parallel size chosen, KV-cache tokens left per replica, which nodes the replicas land on. Type a name and **Approve and apply**. Without an approver the apply is refused.
3. In step 3 press **Config: context length larger than the KV cache**. A 70B model on two H100s with a 32k context cannot start: the page shows the vLLM error (`max seq len ... larger than ... KV cache`), then three fixes, each already dry-run against the cluster and ranked. The top one (fp8 weights and KV cache on the same two GPUs) beats doubling the GPUs.
4. Press **Explain with the model**. The note is rejected and replaced by deterministic text if it states a number the code did not compute.
5. Press **Tenant GPU quota exceeded**, **Fragmented capacity** (15 GPUs free in the pool but no node has 8), then **Hardware: GPU fell off the bus**: nodes go red, the pods are evicted, and the controller reschedules what fits. **Healthy rollout** must come back as "no fault".
6. Run the eval at the bottom: 60 injected cases with per-cause scores and a pass/fail gate.

## Why it is built this way

- **Code decides, the model drafts and explains.** Fit, placement, quota and the ranking of fixes come from tested code. The model only turns text into a spec and writes a summary, and both are checked: a spec that contradicts a number stated in the request is thrown out, and a summary with an invented number is replaced.
- **Fixes are proposed, validated, then applied.** Every option is run through the same planner as a normal rollout before it is shown, so nothing offered can be unschedulable. Apply needs a named approver and is logged.
- **Tensor-parallel groups are gang-scheduled.** A group lands on one node or not at all, which is what makes "15 GPUs free" and "cannot place 8" both true.
- **Honest labels.** The model runs through the portfolio's shared gateway. When a small fallback model or offline text answered, the page says so.

## Run locally

```bash
cd projects/inference-operator-reconciler
pip install -e ".[dev]"
pytest -q                           # 20 tests
python -m reconciler.evaluate       # offline eval, exits 1 under the floor
uvicorn reconciler.api:app --port 8080
```

Set `LLM_GATEWAY_URL` to a gateway that serves `/v1/chat/completions` to enable the model steps. Without it the app is fully functional on the rule-based parse and deterministic text.

## Technical details

- **Stack:** Python 3.11, FastAPI, one static page, stdlib HTTP client. No database: per-browser state in memory (200 sessions kept). Container is non-root, read-only root filesystem, 256 MB.
- **Sizing** (`sizing.py`): weights = parameters x 2 bytes (1 for fp8), split by tensor-parallel size; per-GPU budget = memory x `gpuMemoryUtilization` minus weights minus 2 GiB overhead; KV bytes per token = 2 x layers x KV heads x head dim x dtype bytes (320 KiB for a 70B model in bf16, half in fp8). If the budget cannot hold one `maxModelLen` sequence the error text is vLLM's own. Tensor-parallel sizes are limited to 1, 2, 4 and 8 and must divide the KV head count. A100 is modelled without native fp8.
- **Reconcile** (`reconcile.py`): validate, resolve (`auto` tensor-parallel picks the smallest size that meets the expected concurrency per replica; unset GPU type tries the cheapest type first), check tenant quota, place, and commit. Pods carry a revision hash of the serving-relevant fields, so re-applying an unchanged spec keeps its pods. Node loss evicts, then reconciles best effort and reports `ready/desired`.
- **Scheduler** (`cluster.py`): candidate nodes of the GPU type that are healthy, uncordoned, with enough free GPUs; spread across nodes first, then bin-pack the fullest.
- **Fix ranking:** candidate patches (shorter context, other tensor-parallel size, fp8, other GPU type, fewer or more replicas) are each planned; rank by fewer replicas lost, no change to a pinned GPU type, concurrency met, context kept, relative GPU cost, fewest changes. Distinct outcomes only.
- **Intent drafting** (`intent.py`): prompt asks for one JSON object, 60 tokens, temperature 0. Rules extract the model, tenant, context, concurrency, replicas and fp8 from the text; a model value that differs from a stated one rejects the draft. Gateway 429 is retried with the server's `Retry-After`; on startup the app asks for each sample once so first visitors hit the gateway cache.
- **Eval** (`evaluate.py`): 5 kinds x 12 seeds = 60 cases (context overflow, quota, fragmentation, Xid 79 with and without spare capacity, healthy). Metrics: cause diagnosed, and the top fix passes the planner with concurrency and replicas preserved. Floor 0.95. The cases are synthetic and written alongside the rules: this is a regression gate, not a measure of accuracy on real clusters. Apply is simulated; nothing real is scheduled.
- **API:** `GET /health`, `GET /api/samples`, `GET /api/cluster`, `POST /api/draft`, `POST /api/plan`, `POST /api/apply`, `POST /api/scenario/{kind}`, `POST /api/narrate`, `POST /api/fix`, `GET /api/audit`, `GET /api/eval`, `POST /api/reset`.
- **Deploy:** `scripts/deploy-oracle.sh inference-operator-reconciler` from the repo root.

Part of the [ai-portfolio](https://github.com/MarcBittner/ai-portfolio).
