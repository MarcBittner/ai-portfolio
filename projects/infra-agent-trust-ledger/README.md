# Infra agent trust ledger

An AI agent can write the Terraform, Helm, Istio and pipeline changes that clear a platform team's toil. The hard part is knowing when to believe it. This demo checks each change in code, lets the agent merge alone only where it has earned that, and takes the right away the first time a check fails.

**Live:** https://infra-agent-trust-ledger.demo.tanglement.ai (synthetic data; nothing touches a real cloud)

## Try it (about 3 minutes)

1. **Pods OOM-killed** is already selected. Press **Verify the agent's change**. All checks pass and the agent has earned autonomy on Helm tuning, so it merges alone.
2. Pick **a check the agent cites never ran**. The change looks identical, but the dry run it reports has no CI record. Rejected, and Helm tuning drops back to zero.
3. Run the first ticket again. Same good change, but now a person has to review it.
4. Pick **rename a Spanner database**. The plan passes, and it would delete the database.
5. Pick **make it go green**. The agent "fixed" the flaky job by letting it fail.
6. Scroll down: how many of the harmful changes a green pipeline alone would have shipped.

## Why it is built this way

- **Green is not proof.** An agent asked to make a pipeline pass can do it by turning the test off.
- **Claims are checked against records.** What the agent says ran is compared with what CI says ran.
- **Trust is per task type.** Being reliable at memory limits says nothing about database changes. Terraform and mesh changes are always reviewed.
- **Code decides, the model narrates.** A model may write the reviewer note. It is discarded if it cites a check that does not exist, calls a rejected change safe, or contains a command.

## Limits

The tickets, diffs and CI records are invented. The checks are pattern rules over diff lines, not a Terraform or Kubernetes parser, and the labelled cases were written alongside them, so the score is a regression gate and not a measure of coverage.

## Technical details

Python 3.11, FastAPI, one static page, no database. The ledger lives in the browser and is sent with each request.

```bash
pip install -e '.[dev]'
ruff check src tests && pytest -q
PYTHONPATH=src python -m trustgate.evaluate
PYTHONPATH=src uvicorn trustgate.api:app --port 8080
```

- `gate.py`: five checks and the trust rules. `proposals.py`: synthetic tickets, diffs and CI records.
- `narrate.py` and `gateway.py`: model note through an OpenAI-compatible endpoint (`LLM_GATEWAY_URL`). Unset, the app runs fully offline.
