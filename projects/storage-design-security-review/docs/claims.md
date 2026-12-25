# Claims checked

- "Code decides the verdict." | src/storage_review/api.py:43 | pytest with a stubbed suggestion: same verdict with and without the model
- "A finding comes with a quoted line." | src/storage_review/review.py:28 | read assess(): both finding states carry a cite; pytest checks the samples; live page showed a quote on each
- "A model suggestion needs a line number." | src/storage_review/suggest.py:22 | pytest: line 99 and chatter dropped; live suggestion cited an unrelated line
- "The eval shows its misses." | src/storage_review/evaluate.py:33 | ./run.sh eval: 21 and 7 cases, held-out missed h-public-door
- "Twenty-one cases written with the rules gate the tests." | src/storage_review/cases.py:9 | ./run.sh eval printed cases=21
- "Seven with other wording are only reported." | src/storage_review/cases.py:33 | ./run.sh eval printed cases=7
- "Flaw classes:** ten, covering read checks, write sign-in, quotas, write quorum, replay, delete rights, encryption on the client, node membership, cache keys and admin credentials." | src/storage_review/rules.py:25 | len(RULES) printed 10
- "One finding is left, about the cache, beside the controls found." | src/storage_review/data.py:19 | live step 2: one finding, CACHE-KEY

## Not run

- The git clone line. run.sh setup, test and eval ran on a copy with Python 3.13; serve was not left running.
- Nothing in Try it was left unrun.

## Pictures

- Pending. docs/main.webp and docs/after.webp come from a script.

## Unsure

- Nothing kept that is unsure.
