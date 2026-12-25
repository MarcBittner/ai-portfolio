# Claims

- "**Five metrics use no model.**" | src/evalkit/metrics.py:93 | read metrics.py: standard library only
- "The limit: four of them read only the letters a to z and digits, so two texts in another script can score as identical." | src/evalkit/metrics.py:16 | two different Cyrillic sentences: exact_match 1.0 and token_f1 1.0, contains and semantic 0.0
- "**The judge has a fallback.**" | src/evalkit/judge.py:27 | tests run offline and take the fallback
- "The limit: the route line can still name the model, and a verdict from your browser's Ollama skips this fallback." | src/evalkit/api.py:98 | read the loop: routing is overwritten per pair
- "**The gate checks each metric on its own.**" | src/evalkit/evaluate.py:35 | live: gate FAIL names contains
- "**A local judge can run from your browser.**" | src/evalkit/api.py:78 | posted correct=true for a wrong pair: llm_judge 1.0
- "The limit: the server does not check whether a posted verdict is right." | src/evalkit/api.py:87 | posted correct=true for a wrong pair: llm_judge 1.0
- "through the API, a minimum such as 0.5 on a metric that was not run fails." | src/evalkit/evaluate.py:43 | threshold on contains with only exact_match run: gate failed
- "`/evaluate` refuses unknown metric names." | src/evalkit/api.py:64 | tests/test_api.py
- "Some malformed model replies fail the request." | src/evalkit/llm.py:129 | fake gateway with empty choices: HTTP 500
- "`refusal_match` shows where only one side of a pair declined to answer." | src/evalkit/metrics.py:81 | live: 0.667 on the refusal example

## Not run
- `git clone` in Run it: the repository was already checked out; the other commands were run in a copy of the folder.

## Pictures
Pending: a script adds docs/main.webp and docs/after.webp.

## Unsure
None.
