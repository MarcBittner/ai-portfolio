# Terraform change rollback gate

Before `terraform apply` touches AWS, this answers two questions: how risky is the change, and how will you undo it if it goes wrong. It reads the plan, scores each resource, picks a rollback strategy, and lets the apply through only when that strategy is ready.

**Live:** https://terraform-change-rollback-gate.demo.tanglement.ai · The examples are for a fictional roadside dispatch service. Nothing touches a real cloud.

## Try it (about three minutes)

1. The page opens on a new release of the dispatch API: **Needs approval**, rolled back by blue/green with an automatic switch. Press **Approve apply** straight away and it tells you what is missing.
2. Tick the conditions, type a name, approve. Then press **Rehearse a bad deploy** and watch the monitor alarm and traffic move back.
3. Pick **rename the jobs database**. It looks like a tidy-up, but Terraform would delete the database and create an empty one. Blocked: there is no rollback.
4. Pick **debugging access for a provider integration**: port 22 open to the internet. Blocked.
5. Pick **bigger database before storm season**: snapshot first, change off peak.
6. Press **Ask the model for the reviewer note**, then **Run the labelled cases**.

## Why it is built this way

- A rollback chosen during an outage is chosen badly. The plan already says what will change, so the way back can be decided before the apply.
- "Block anything that deletes" is the usual shortcut. It misses an open port and a database resize, and it stops harmless replacements. The scorecard shows both side by side.
- Code makes the decision. The model only writes the note a reviewer reads, and the note is discarded if it names a resource that is not in the plan or calls a blocked change safe.

## Technical details

Python 3.11, FastAPI, one static page, no database.

- `src/rollgate/rules.py`: per-resource scoring and strategy choice over `terraform show -json` output (ECS, Lambda, RDS and other data stores, security groups, IAM, network path, Datadog monitors).
- `src/rollgate/narrate.py`: model note through an OpenAI-compatible gateway (`LLM_GATEWAY_URL`), with checks and a code-written fallback.
- `src/rollgate/drill.py`: the rollback rehearsal. It is a scripted simulation, not a live deploy.
- Audit log is in memory and resets on restart.

In a pipeline (GitHub Actions, CircleCI, or a Terraform Cloud run), the exit code gates the apply: 0 apply, 1 needs approval, 2 blocked.

```bash
terraform show -json plan.out > plan.json
PYTHONPATH=src python -m rollgate plan.json
```

Run and test:

```bash
pip install -e '.[dev]'
ruff check src tests && pytest -q
PYTHONPATH=src python -m rollgate.evaluate
PYTHONPATH=src uvicorn rollgate.api:app --port 8080
```
