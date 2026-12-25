# Claims

- "Each agent declares what it reads." | src/handofflab/core.py:14 | probe: "my social is 123456789" and "123 45 6789" were not removed; dashed form removed live.
- "In the typed contract, an agent gets the latest message and only its listed fields." | src/handofflab/core.py:79 | live "What the agent was given" panels; tests/test_core.py packet test passed.
- "The typed contract quotes the current balance." | src/handofflab/core.py:123 | live "Balance changes mid-chat": typed contract replied $112.40 while its packet showed $312.40; rolling summary replied $312.40.
- "Code decides what happens." | src/handofflab/core.py:109 | read of act(); probe of a proposal outside the list in tests/test_core.py passed.
- "A model, if asked, can only suggest which agent gets the newest message." | src/handofflab/api.py:57 | live typed message routed by model to the hardship agent.
- "The miss is on show." | src/handofflab/evals.py:34 | evaluate("contract") failed indirect-hardship only; live report listed it.

- "Release checks: at least 90% of golden cases, no privacy or wrong-figure failure, p95 time per turn at most 2000 ms and average model cost per conversation at most $0.009." | src/handofflab/evals.py:45 | THRESHOLDS pass_rate_min 0.90; live report showed "at least 90%".

## Not run

- The `LLM_GATEWAY_URL` route was not run locally. It was run on the live demo, where a small model answered.

## Pictures

Pending; a script adds docs/main.webp and docs/after.webp.

## Unsure

None.
