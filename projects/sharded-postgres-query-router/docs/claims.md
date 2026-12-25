# Claims

- "Results are compared with an unsplit copy." | src/shardrouter/execute.py:53 | live: point and revenue queries reported the same rows
- "A model rewrite must earn its place." | src/shardrouter/execute.py:62 | live: model proposal rejected, stored rewrite shown
- "Cutover waits for the check." | src/shardrouter/reshard.py:85 | live: lost write blocked cutover
- "Data: 400 customers and 6000 orders, generated from a fixed seed and placed by a hash of customer id." | src/shardrouter/data.py:42 | evaluate run; live reshard reported 6000 rows

## Not run

- Nothing: the five steps were pressed on the live page; pytest (79 passed) and the eval (51/51) ran locally.

## Pictures

- pending

## Unsure

- none
