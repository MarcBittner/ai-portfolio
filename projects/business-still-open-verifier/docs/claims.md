# Claims

- "The status is computed by code." | src/gate/domain.py:54 | pytest and live page
- "Official sources weigh 3, listings and news 2, reviews 1." | src/gate/domain.py:19 | code read
- "A model answer is accepted only if its status, cited ids and date equal the computed ones." | src/gate/domain.py:105 | live page: model answer rejected; pytest
- "Old evidence fades." | src/gate/domain.py:49 | code read of recency
- "It counts in full for 30 days, half up to 90, a quarter up to 180, and nothing after that." | src/gate/domain.py:51 | live case closed-in-march ignored the January page
- "Stale means unknown." | src/gate/domain.py:62 | live case only-stale returned unknown
- "When no piece of evidence is within 180 days, the computed status is unknown." | src/gate/domain.py:62 | live case only-stale
- "The tie case is not guessed." | src/gate/domain.py:42 | live case tie showed no proposal
- "The built-in tie case returns before any model is asked." | src/gate/engine.py:40 | code read
- "Five invented businesses with dated evidence" | src/gate/domain.py:29 | live page
- "Five wrong answers written by hand" | src/gate/domain.py:121 | live page
- "Past 200 runs, new ones share an id and overwrite each other." | src/gate/api.py:60 | code read
- "Eval: ten rows: five cases and five wrong proposals." | src/gate/evaluate.py:12 | python -m gate.evaluate printed 10/10

## Not run

- none of the Try it steps were skipped; all were run on the live address.

## Pictures

- pending

## Unsure

- none
