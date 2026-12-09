# Platform change adoption desk

A platform team rarely fails at writing a change. It stalls at getting it onto every cluster: a team still depends on the old way, another is in a freeze, a third never answers. This is a small working desk for that job, on a made-up fleet of 16 Kubernetes clusters across AWS, GCP and Azure.

**Live:** https://platform-change-adoption-desk.demo.tanglement.ai

## Try it (about 3 minutes)

1. Leave "Replace static cloud keys with workload identity" selected and press **Start the canary wave**, then **Run the next wave**. The health gate halts on a cluster with too many errors and holds every later wave.
2. Press **Reset**, then **Read the replies**. A model labels what each team wrote; a keyword reader runs beside it and disagreements are marked.
3. Note the team that says "All set" while the scan shows it is not. Press **Approve these labels and replan**: freezes move to a later wave, objections are held for a decision.
4. Press **Draft for app teams**. Code writes the facts; the model only adds why the change is worth making, and is thrown away if it slips in a number or a name.
5. Press **Triage the queue** and change the number of engineers to see what no longer fits the quarter. Where the model and the keyword reading disagree, the row is marked and the model's label does not move the work.

## Why it is built this way

- **Code plans and gates; the model reads and writes.** Waves, blockers and halts are ordinary tested code.
- **A reply can slow a change down, never force it through.** "We are ready" does not schedule a cluster the scan blocks, whatever the message says.
- **A person approves the labels**, and can overrule any of them, before the plan changes.
- **Honest about the model.** The page says which tier answered, and when none did.
- **Capacity is explicit.** Half of each engineer's quarter is kept for on-call, tactical work and leave.

![Fleet dashboard](docs/dashboard.png)

## Technical details

Python 3.11, FastAPI, one static page, no database. Nothing connects to a cloud account.

```
pip install -e .[dev]
uvicorn adoptdesk.api:app --port 8080
python -m adoptdesk.evaluate    # non-zero exit if a safety case does not hold
pytest -q && ruff check src tests
```

- `fleet.py`: the synthetic fleet, three changes and the sample replies. `plan.py`: waves, holds and the 1% error gate.
- `read.py`: the model labelling and the keyword fallback. `note.py`: the facts, and the check on the model's paragraph. `intake.py`: queue against capacity.
- `/metrics`: Prometheus text for cost, drift items and plan state. `deploy/grafana/dashboard.json` imports into Grafana with any Prometheus data source.
- `deploy/terraform/`: EKS, GKE and AKS modules with private endpoints and workload identity, plus one canary cluster per cloud. They pass `terraform validate`; they have not been applied to real accounts.
- `LLM_GATEWAY_URL`: any OpenAI-compatible endpoint.

Limits: the canary error rates are scripted, not measured. The fleet metrics describe the starting plan and do not follow clicks on the page. Effort estimates are planning assumptions. The keyword table on the page scores the fallback only, on a dozen phrases; it says nothing about the model.
