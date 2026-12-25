# Claims

- "A blocked request reaches no provider." | src/llm_inference_router/engine.py:76 | probe of Engine and the live page: the card sample gave rule pii-card; test_policy_block_makes_no_provider_call passed
- "Before a chat request is cached or ranked, rules check the system text and last user message for patterns such as a card number or a US social security number." | src/llm_inference_router/policy.py:10 | test_policy_rules and the live page card sample
- "A card number with two spaces between its groups, or with dots, passes." | src/llm_inference_router/policy.py:11 | policy.check on "4111  1111 1111 1111" and "4111.1111.1111.1111": both allowed
- "A routed decision can be run again." | src/llm_inference_router/engine.py:177 | 150 requests with breaks and a seed 7 rerun: replay true for all 150; "Explain + replay" on the live page gave true
- "A provider that keeps failing is left out." | src/llm_inference_router/engine.py:45 | broke one provider, sent four requests: two attempts twice, then one attempt and breaker_open
- "After two failures in a row it is shut off, and later requests skip it." | src/llm_inference_router/engine.py:12 | same probe
- "Quality comes from a table, not from the prompt." | src/llm_inference_router/benchmark.py:10 | route_preview before and after run_benchmark(7)
- "Each provider gets pass or fail on eight items per task type, from a seeded simulation." | src/llm_inference_router/benchmark.py:7 | test_benchmark_deterministic_and_seed_sensitive passed
- "**Run seed 7** changes the table and, for some requests, the first choice." | src/llm_inference_router/benchmark.py:10 | compared first choices for five samples and four goals before and after seed 7: several differ
- "Answer text carries its source." | src/llm_inference_router/gateway.py:35 | live page showed "answer tier: fallback" with the gateway's label
- "Five synthetic profiles in `providers.py`; answer text from a gateway set by `LLM_GATEWAY_URL`" | src/llm_inference_router/providers.py:24 | read the catalogue
- "The five providers, their prices, speeds and quality scores are invented." | src/llm_inference_router/providers.py:24 | read the catalogue

## Not run

- Run it: `./run.sh setup`, `test`, `eval` and `serve` were run in a copy of the folder on Python 3.13, not 3.11.
- A local run with `LLM_GATEWAY_URL` set was not tried. The live demo showed gateway text.

## Pictures

Pending: a script adds `docs/main.webp` and `docs/after.webp`.

## Unsure

None.
