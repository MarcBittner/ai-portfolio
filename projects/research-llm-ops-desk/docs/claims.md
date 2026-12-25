# Claims

- "Queries, prices and results are made up or simulated, and no model is called." | src/llmops_desk/models.py:27 | rng_for hashes its parts; two runs gave the same numbers
- "All 400 requests now finish within it, mostly on the smaller models." | src/llmops_desk/reliability.py:54 | live page: within 100%, degraded-small-only 382
- "A spike should shorten answers, not stretch the queue." | src/llmops_desk/reliability.py:65 | spike p95 61304 ms without modes, 5310 ms with
- "With degradation on, a request that has waited too long skips the frontier model, and longer waits lead to a cached answer or shedding." | src/llmops_desk/reliability.py:65 | read simulate(); degraded-cache and shed were 0 in all four scenarios
- "A reply must be JSON with the keys answer, sources and confidence, with sources as a list." | src/llmops_desk/reliability.py:35 | test_structured_output_validation: missing keys and a string of sources rejected
- "A bad one is retried once on the same tier before the next is tried." | src/llmops_desk/reliability.py:84 | read the retry branch
- "If the last tier also fails, the request is still counted as served." | src/llmops_desk/reliability.py:92 | read: modes served is incremented after the loop without a check
- "Accuracy may drop by at most 0.03, calibration error on the held-out half must be 0.10 or less, and cost must fall by 10% (waived for the baseline)." | src/llmops_desk/evals.py:99 | pressed both gates on the live page; baseline gate passed with saving 0.0
- "It does not change the gate result." | src/llmops_desk/api.py:41 | online() is added after gate(); router-v2 passed with a significant drop
- "Needs Python 3.11 or newer. The app is then at http://127.0.0.1:8057." | pyproject.toml:11 | ran ./run.sh setup, test, serve in a copy
- "**Load:** 400 requests, 12 at a time, 8 s budget." | src/llmops_desk/reliability.py:8 | read SCENARIOS and BUDGET_MS
- "**Gate data:** 300 generated queries in four workloads." | src/llmops_desk/evals.py:15 | dataset(300)
- "Calibration is fitted on the first 150 and measured on the other 150." | src/llmops_desk/evals.py:105 | read gate()
- "It simulates 4,000 sessions split between the two setups and flags a significant drop." | src/llmops_desk/evals.py:135 | live page: 4000 sessions

## Not run

- Every Try it step was run on the live page.

## Pictures

- pending

## Unsure

- None.
