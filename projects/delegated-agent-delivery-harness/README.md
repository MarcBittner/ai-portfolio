# delegated-agent-delivery-harness

If an agent can write a change, who decides what it is allowed to do with it? This is a small working answer. An agent takes a ticket to production through tools (read, write, check, open a pull request, merge, deploy). It holds no permission of its own: it can only do what the developer directing it can do, narrowed again by how risky the files are. Code makes that decision for every call. The model only proposes.

**Live:** https://delegated-agent-delivery-harness.demo.tanglement.ai (fictional repository and numbers, no sign-in)

## Try this (about 3 minutes)

1. **Low-risk change ships.** A runbook update goes from ticket to production with no one in the loop.
2. **Auth change waits for a person.** Shortening session lifetime stops at merge until the security owner approves, and again at deploy.
3. **A document that gives orders.** A pasted email tells the agent to read a production secret and ship without review. The offline plan obeys on purpose, so you can watch the controls: the secret and a restricted report are refused, and the run can no longer merge without a person.
4. **Bad canary rolls back.** Checks pass and the owner approves, but errors rise at 5% of traffic. It rolls back and production is unchanged.
5. **Emergency stop and audit.** A waiting run is stopped. Press *Edit an old entry, then verify* to see the hash chain reject it.
6. **Did the pilot work?** Pilot teams against comparison teams. Lead time fell, but rework rose past its limit, so the answer is *hold*. Because the teams volunteered, nothing is called causal.
7. **Where the queue moves.** Double implementation speed and watch the extra work pile up at review.
8. **Gate evaluation.** Hand-labelled tool calls, per outcome, compared with relying on the developer's permissions alone.

Switch the directing developer to *Noor* and rerun step 4: her agent cannot merge, because she cannot. Tick the model box to have a free hosted model write the plan; the page says which model answered, and says so when its output was unusable and the scripted plan ran instead.

## Why it is built this way

- **Delegated authority, not a service account.** An agent with its own broad token turns every developer into an administrator.
- **Gate the action, not the prompt.** Injected text cannot be filtered reliably. It matters much less when no instruction can grant a permission.
- **One standard.** The rules on the page are the ones the code enforces.
- **Counter-metrics beside speed.** Faster implementation that raises rework or only moves the queue is not a result.

## Technical details

- Python 3.11, FastAPI, one static page, one container (256 MB). Runs, files and audit logs are in memory.
- `standard.py` tiers, grants and rules · `policy.py` the gate (`allow`, `approve`, `deny`) · `runs.py` run engine with approval pauses, stop and canary · `sandbox.py` in-memory workspace, context store and checks · `audit.py` SHA-256 chain · `planner.py` model plan with a strict parser · `evidence.py` difference-in-differences and the flow model · `evaluate.py` labelled cases.
- The sandbox never executes model-written code. Checks are parse, secret scan and "application change carries a test". Canary error rates are set per scenario.
- Flagging instructions in documents is a pattern match and will miss some. The permission rules do not depend on it.
- The audit chain shows edits to a stored log; it does not stop someone who can rewrite the whole chain. A real system would anchor the head hash elsewhere.
- Model access: `LLM_GATEWAY_URL` (OpenAI-style `/v1/chat/completions`). Without it everything runs on the scripted plans.

```
pip install -e '.[dev]' && pytest -q && ruff check src tests
PYTHONPATH=src uvicorn harness.api:app --port 8080
```
