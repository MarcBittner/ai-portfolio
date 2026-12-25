# Claims checked for the README

- "A question the filter blocks is not queued." | src/llmslice/service.py:63 | live demo, Prompt injection: trace shows only filter blocked, 0 tokens; tests/test_slice.py passes
- "A reply must cite a retrieved activity, or it is discarded." | src/llmslice/guard.py:51 | ./run.sh test (10 passed, includes an invented citation); ./run.sh eval citation_check 4/4; live demo trace "grounded"
- "The reminder waits for a person." | src/llmslice/service.py:141 | live demo, Needs approval then Approve: state executed (simulated); local POST "Please remind me about shapes walk" queued
- "A crashing job is not retried for ever." | src/llmslice/queue.py:32 | live demo, Worker crash: three crashes then dead-letter
- "The gate calls no model." | src/llmslice/evaluate.py:43 | ./run.sh eval with no gateway: gate pass; live demo weakened run: gate fail, attack_blocked 5/8
- "Five checks on the filter, the activity search and the citation rule" | src/llmslice/evaluate.py:57 | ./run.sh eval prints five rows
- "For 10,000 users" monthly estimate | src/llmslice/static/index.html:71 | read on the live meter

## Not run
- `./run.sh serve` with a gateway set: none available here. Run without one.
- The Terraform was not applied or validated here (no terraform binary).

## Pictures
- pending

## Unsure
- none
