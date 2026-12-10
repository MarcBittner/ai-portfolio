# branch-environment-planner

Give every engineer, and every AI agent, an isolated, production-like copy of the product for one branch, and have it delete itself. You say which branch and which files changed; the app works out which services need their own copy, how the database is cloned and masked, how long it takes, what it costs, and what is not allowed. The example product is a card marketplace on AWS.

**Live:** https://branch-environment-planner.demo.tanglement.ai. All data is synthetic and no cloud account is touched.

![The plan for a pricing change](docs/screenshot.png)

## Try it in three minutes

1. The page opens on an **engineer changing card pricing**. Only pricing and the two services that call it get their own copy; the rest are shared with staging. You see the time until ready, the cost, and what a full copy of staging would have cost instead.
2. Press **Spin it up**. It appears under Running environments with its delete time.
3. Press **AI agent changes loan terms**. It is blocked: an agent may hold an environment for 4 hours, not 12. Press **Use the safe version**, then spin it up.
4. Press **Move the clock 4 hours**. The agent's environment deletes itself and the log shows nothing left behind.
5. Press **Search bug, asks for real customer data**. Raw production data is refused; the safe version uses a masked copy and builds its own small search index.
6. Under **Leftovers nobody owns**, remove the hand-made resources that have been billing for months.
7. Type a request in plain words and press **Read my request**.

## Why it is built this way

- Copy as little as possible. A branch gets the services it changed and whatever calls them, so a test request actually reaches the new code. Everything else is routed to staging, which keeps the bill and the wait small.
- The database is never shared. Migrations run on the branch's own clone, and masking finishes before any service can connect.
- Teardown is decided first. Every resource carries the environment's tag and the delete time is set at creation.
- Agents get less than people: a shorter lifetime and a role that cannot change permissions or infrastructure.
- Code decides, the model reads and words. The model turns a sentence into a request and phrases the result. It cannot remove a guardrail trigger that is plainly in the words, and a reply with a number that is not in the facts is thrown away.

## Run it

```bash
cd projects/branch-environment-planner
pip install -e ".[dev]"
uvicorn branchenv.api:app --port 8042      # open http://127.0.0.1:8042
pytest -q
```

Set `LLM_GATEWAY_URL` to an OpenAI-compatible gateway to use a model. Without it, built-in rules do both jobs and the page says so.

## Technical details

- `plan.py`: service graph, branch-copy selection (changed services plus transitive callers; a change under `libs/` copies all), build steps with start times, hourly cost lines, three guardrails (`RAW-DATA`, `TTL-CAP`, `BUDGET`) and the nearest request that passes them.
- `fleet.py`: per-visitor simulated account with a clock, scheduled teardown and a leftover sweep. Held in memory.
- `llm.py`: request reading and plan wording through the gateway, each with a rule-based fallback.
- Prices and durations are illustrative constants, not a quote from AWS. Nothing here calls AWS; a real build would drive Terraform and Aurora cloning from the same plan.
