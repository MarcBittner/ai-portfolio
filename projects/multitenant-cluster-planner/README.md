# multitenant-cluster-planner

A design review for a shared GPU Kubernetes cluster that hosts eight tenants. It answers one question: which tenants should stay in a shared control plane, which need their own virtual cluster, and which need a hosted control plane or a cluster of their own, and what breaks if you move them.

**Live:** https://multitenant-cluster-planner.demo.tanglement.ai (synthetic tenants, nothing real)

## Try it in three minutes

1. Open the page. The cluster is preloaded: the host API server is at 131% of capacity, etcd is at 87% of its quota, and GPU quota is over what the cluster has. Click a tenant to compare the four isolation models for it (feasibility, isolation score, cost per month, how many tenants share its failure domain).
2. Press **Analyze**. Five problems appear with the numbers behind them, and four changes are proposed. One change fixes two problems at once.
3. Read a change: the diff, and the blast radius (tenants, pods and GPUs it disrupts).
4. Press **Apply** on a change straight away. It is refused: nothing is applied without approval. Press **Approve**, then **Apply**. The audit log records both, and the findings list shrinks.
5. Press **Try an oversized change**. It proposes moving all eight tenants at once. The blast-radius gate blocks it and says why, and Approve is refused.
6. Open **Decision record** and draft it. The table and numbers come from code. A model writes the rationale and risks. The page says which model answered, and shows a plain template instead if the model's text cites a number or tenant the code did not compute.
7. Open **Eval** to see the planner scored against a hand-labelled answer key, with a floor on every row.

## Why it is built this way

- Code decides, the model narrates. API load, etcd size, GPU quota, cost and blast radius are arithmetic, tested to the digit. The model only drafts prose, and its text is checked before it is shown.
- A change is a proposal. It has a diff, a blast-radius check, an approval step and an audit entry. The apply step is a simulation.
- The planner groups problems that share a fix. Moving the heaviest API caller out of the shared control plane also brings etcd back under its alert line.
- The eval is honest about one disagreement: the key says a batch tenant should have its own virtual cluster (it installs scheduler CRDs), the planner's rules say shared. The score is 87.5% against a floor of 85%.

## Run it

```
pip install -e ".[dev]"
pytest -q
python -m clusterplan.evalrun          # offline eval, exits 1 below the floors
uvicorn clusterplan.api:app --port 8080
```

Set `LLM_GATEWAY_URL` to use a model. Without it the decision record uses its deterministic template.

## Technical details

- Python 3.11, FastAPI, a single static page. State is per browser session, in memory, and capped at 200 sessions.
- The tenant model: namespaces in a shared control plane; a virtual cluster per tenant (its own API server on the host, syncing a share of objects to the host: 10% of API calls, 30% of objects); a hosted control plane per tenant on dedicated nodes (the Kamaji pattern, nothing on the host); a dedicated cluster. The shares and cost constants are in `data.py` and `model.py`.
- Cost is control-plane vCPU and GiB per month at $0.03 per vCPU-hour and $0.004 per GiB-hour.
- Limits: host API capacity 1600 qps, with the fix targeting 95%; etcd quota 2048 MiB with an alert at 85% at 3.5 KiB per object; 96 allocatable GPUs. The gate allows at most 2 tenants, 35% of pods and 25% of GPUs in one change.
- Detectors (`detect.py`): API saturation, etcd pressure, conflicting CRD versions in one control plane, a regulated tenant on shared nodes, GPU quota over allocatable.
- Grounding check (`adr.py`): every number in the model's text must appear in the facts given to it, and any hyphenated name that starts like a tenant must be a real tenant.
- LLM: the shared gateway's `/v1/chat/completions`, with the visitor's address passed through. Tiers other than a hosted free model are labelled in the page. The gateway's offline tier is treated as no answer.
- Container: non-root, listens on `$PORT`, `GET /health`, 256 MB.
- The tenant data and the answer key are synthetic and shaped like a GPU cloud's tenant mix. Real use means replacing `data.py:seed` with a read of the cluster.
